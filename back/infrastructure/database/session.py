
"""
ODGE 异步数据库会话管理。

负责：
1. 异步数据库引擎
2. 异步 Session 工厂
3. 数据库事务管理
4. SQLite WAL 配置
5. SQLite 外键约束
6. 数据库健康检查
7. 数据库资源释放

设计原则：
1. 不依赖 FastAPI
2. 不在模块导入时连接数据库
3. 不自动创建业务数据表
4. 每个业务操作使用独立 Session
5. 事务边界由业务服务层控制
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import (
    Settings,
    get_settings,
)

from app.core.logging import get_logger


log = get_logger("database")


# ============================================================
# 01. SQLite 连接配置
# ============================================================

SQLITE_BUSY_TIMEOUT_MS = 5000


def configure_sqlite_connection(
    dbapi_connection,
    connection_record,
) -> None:
    """
    配置每一个新建立的 SQLite 数据库连接。

    注意：
    foreign_keys 和 busy_timeout 属于连接级配置，
    因此每个连接都需要执行。
    """

    cursor = dbapi_connection.cursor()

    try:

        # 数据库锁等待时间
        cursor.execute(
            f"PRAGMA busy_timeout = {SQLITE_BUSY_TIMEOUT_MS}"
        )

        # 启用外键约束
        cursor.execute(
            "PRAGMA foreign_keys = ON"
        )

        # 优先保证事务持久性
        cursor.execute(
            "PRAGMA synchronous = FULL"
        )

    finally:

        cursor.close()


# ============================================================
# 02. Database Manager
# ============================================================

class DatabaseManager:
    """
    ODGE 数据库管理器。

    管理：
    1. AsyncEngine
    2. AsyncSession Factory
    3. 数据库初始化状态
    4. 数据库连接生命周期

    一个应用实例通常只需要一个 DatabaseManager。
    """

    def __init__(
        self,
        settings: Settings | None = None,
    ) -> None:

        self.settings = (
            settings or get_settings()
        )

        self._engine: AsyncEngine | None = None

        self._session_factory: (
            async_sessionmaker[AsyncSession] | None
        ) = None

        self._initialized = False

    # --------------------------------------------------------
    # 03. 数据库状态
    # --------------------------------------------------------

    @property
    def initialized(self) -> bool:
        """数据库是否已经完成初始化。"""

        return self._initialized

    @property
    def engine(self) -> AsyncEngine:
        """获取异步数据库引擎。"""

        if (
            self._engine is None
            or not self._initialized
        ):
            raise RuntimeError(
                "Database has not been initialized"
            )

        return self._engine

    @property
    def session_factory(
        self,
    ) -> async_sessionmaker[AsyncSession]:
        """获取数据库 Session 工厂。"""

        if (
            self._session_factory is None
            or not self._initialized
        ):
            raise RuntimeError(
                "Database session factory is not initialized"
            )

        return self._session_factory

    # --------------------------------------------------------
    # 04. 数据库初始化
    # --------------------------------------------------------

    async def initialize(self) -> None:
        """
        初始化数据库引擎和会话工厂。

        该方法应在应用启动阶段调用。

        不负责创建业务表，
        不负责执行数据库迁移。
        """

        if self._initialized:
            return

        database_config = self.settings.database

        database_config.path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        log.info("Database initialization started")

        engine = create_async_engine(
            database_config.url,

            # 医疗数据治理场景禁止直接输出 SQL 参数
            echo=False,

            hide_parameters=True,

            pool_pre_ping=True,

            connect_args={
                "timeout": (
                    SQLITE_BUSY_TIMEOUT_MS / 1000
                ),
            },
        )

        # SQLite 连接级配置
        event.listen(
            engine.sync_engine,
            "connect",
            configure_sqlite_connection,
        )

        try:

            # ------------------------------------------------
            # 启用 WAL 模式
            # ------------------------------------------------

            async with engine.connect() as connection:

                result = await connection.execute(
                    text("PRAGMA journal_mode = WAL")
                )

                journal_mode = str(
                    result.scalar_one()
                ).lower()

                if journal_mode != "wal":

                    raise RuntimeError(
                        "Failed to enable SQLite WAL mode"
                    )

                await connection.commit()

            # ------------------------------------------------
            # 验证数据库连接
            # ------------------------------------------------

            async with engine.connect() as connection:

                result = await connection.execute(
                    text("SELECT 1")
                )

                if result.scalar_one() != 1:

                    raise RuntimeError(
                        "Database connection check failed"
                    )

            # ------------------------------------------------
            # 创建 Session Factory
            # ------------------------------------------------

            session_factory = async_sessionmaker(
                bind=engine,

                class_=AsyncSession,

                expire_on_commit=False,

                autoflush=False,
            )

        except BaseException as exc:

            await engine.dispose()

            log.bind(
                error_type=type(exc).__name__,
            ).error(
                "Database initialization failed"
            )

            raise

        self._engine = engine

        self._session_factory = session_factory

        self._initialized = True

        log.info("Database initialized successfully")

    # --------------------------------------------------------
    # 05. 创建独立 Session
    # --------------------------------------------------------

    def create_session(self) -> AsyncSession:
        """
        创建新的数据库 Session。

        调用者负责关闭 Session，
        不建议直接在 API 中使用该方法。
        """

        return self.session_factory()

    # --------------------------------------------------------
    # 06. 普通数据库会话
    # --------------------------------------------------------

    @asynccontextmanager
    async def session(
        self,
    ) -> AsyncIterator[AsyncSession]:
        """
        获取独立数据库会话。

        不自动提交事务。

        适用于：
        1. 普通查询
        2. 调用者显式控制事务
        3. Repository 层读操作
        """

        async with self.create_session() as session:

            try:

                yield session

            except BaseException:

                await session.rollback()

                raise

    # --------------------------------------------------------
    # 07. 自动事务管理
    # --------------------------------------------------------

    @asynccontextmanager
    async def transaction(
        self,
    ) -> AsyncIterator[AsyncSession]:
        """
        自动管理数据库事务。

        正常完成：
            Commit

        发生异常：
            Rollback

        最终：
            Close Session

        适用于需要原子性的业务写操作。
        """

        async with self.create_session() as session:

            async with session.begin():

                yield session

    # --------------------------------------------------------
    # 08. 数据库健康检查
    # --------------------------------------------------------

    async def health_check(self) -> bool:
        """
        检查数据库是否可访问。

        不创建数据表，
        不修改业务数据。
        """

        if not self.initialized:
            return False

        try:

            async with self.engine.connect() as connection:

                result = await connection.execute(
                    text("SELECT 1")
                )

                return result.scalar_one() == 1

        except Exception as exc:

            log.bind(
                error_type=type(exc).__name__,
            ).warning(
                "Database health check failed"
            )

            return False

    # --------------------------------------------------------
    # 09. 数据库运行状态
    # --------------------------------------------------------

    async def get_status(self) -> dict:
        """
        获取数据库基础运行状态。

        不返回数据库文件路径，
        不返回连接字符串或业务数据。
        """

        if not self.initialized:

            return {
                "type": "sqlite",
                "initialized": False,
                "healthy": False,
            }

        try:

            async with self.engine.connect() as connection:

                version_result = await connection.execute(
                    text("SELECT sqlite_version()")
                )

                journal_result = await connection.execute(
                    text("PRAGMA journal_mode")
                )

                foreign_keys_result = (
                    await connection.execute(
                        text("PRAGMA foreign_keys")
                    )
                )

                timeout_result = await connection.execute(
                    text("PRAGMA busy_timeout")
                )

                synchronous_result = await connection.execute(
                    text("PRAGMA synchronous")
                )

                return {
                    "type": "sqlite",

                    "initialized": True,

                    "healthy": True,

                    "version": (
                        version_result.scalar_one()
                    ),

                    "journal_mode": (
                        journal_result.scalar_one()
                    ),

                    "foreign_keys": bool(
                        foreign_keys_result.scalar_one()
                    ),

                    "busy_timeout_ms": (
                        timeout_result.scalar_one()
                    ),

                    "synchronous": (
                        synchronous_result.scalar_one()
                    ),
                }

        except Exception as exc:

            log.bind(
                error_type=type(exc).__name__,
            ).warning(
                "Failed to retrieve database status"
            )

            return {
                "type": "sqlite",
                "initialized": self.initialized,
                "healthy": False,
            }

    # --------------------------------------------------------
    # 10. 释放数据库资源
    # --------------------------------------------------------

    async def close(self) -> None:
        """
        关闭数据库引擎并释放连接池资源。

        应在应用关闭阶段调用。

        调用前应确保业务任务和 Session 已经结束。
        """

        engine = self._engine

        self._initialized = False

        self._session_factory = None

        self._engine = None

        if engine is not None:

            await engine.dispose()

            log.info("Database resources released")
