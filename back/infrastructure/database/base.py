
"""
ODGE 数据库基础模型。

负责：
1. SQLAlchemy ORM 基类
2. 数据库约束命名规范
3. UUID 主键
4. UTC 时间戳
5. 可选逻辑删除
6. 通用 ORM 基础模型

设计原则：
1. 使用 SQLAlchemy 2.0
2. 兼容 SQLite 和 PostgreSQL
3. 不依赖 FastAPI
4. 不在此处创建数据库连接
5. 不在此处实现业务模型
"""

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import DateTime, MetaData, String
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
)
from sqlalchemy.types import TypeDecorator


# ============================================================
# 01. 数据库约束命名规范
# ============================================================

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",

    "uq": "uq_%(table_name)s_%(column_0_N_name)s",

    "ck": "ck_%(table_name)s_%(constraint_name)s",

    "fk": (
        "fk_%(table_name)s_"
        "%(column_0_N_name)s_"
        "%(referred_table_name)s"
    ),

    "pk": "pk_%(table_name)s",
}


metadata = MetaData(
    naming_convention=NAMING_CONVENTION,
)


# ============================================================
# 02. 公共工具函数
# ============================================================

def generate_uuid() -> str:
    """生成标准 UUID V4 字符串。"""

    return str(uuid4())


def utc_now() -> datetime:
    """返回带 UTC 时区的当前时间。"""

    return datetime.now(timezone.utc)


# ============================================================
# 03. UTC 时间字段类型
# ============================================================

class UTCDateTime(TypeDecorator[datetime]):
    """
    统一 UTC 时间字段。

    SQLite 本身不完整支持带时区的 datetime。

    因此：
    1. 写入前统一转换为 UTC
    2. SQLite 中存储无时区的 UTC 时间
    3. 读取时恢复 UTC 时区
    4. PostgreSQL 使用带时区的时间字段
    """

    impl = DateTime

    cache_ok = True

    def load_dialect_impl(
        self,
        dialect: Dialect,
    ):
        if dialect.name == "sqlite":

            return dialect.type_descriptor(
                DateTime(timezone=False)
            )

        return dialect.type_descriptor(
            DateTime(timezone=True)
        )

    def process_bind_param(
        self,
        value: datetime | None,
        dialect: Dialect,
    ) -> datetime | None:

        if value is None:
            return None

        if (
            value.tzinfo is None
            or value.utcoffset() is None
        ):
            raise ValueError(
                "Datetime must contain timezone information"
            )

        value = value.astimezone(timezone.utc)

        if dialect.name == "sqlite":

            return value.replace(
                tzinfo=None,
            )

        return value

    def process_result_value(
        self,
        value: datetime | None,
        dialect: Dialect,
    ) -> datetime | None:

        if value is None:
            return None

        if (
            value.tzinfo is None
            or value.utcoffset() is None
        ):
            return value.replace(
                tzinfo=timezone.utc,
            )

        return value.astimezone(
            timezone.utc,
        )


# ============================================================
# 04. SQLAlchemy ORM 基类
# ============================================================

class Base(DeclarativeBase):
    """
    所有 ODGE ORM 模型的根基类。

    统一管理：
    1. MetaData
    2. ORM Registry
    3. 数据库约束命名
    """

    metadata = metadata


# ============================================================
# 05. UUID 主键 Mixin
# ============================================================

class UUIDMixin:
    """
    为模型提供统一 UUID 主键。

    使用字符串形式存储，
    便于 SQLite、PostgreSQL 和 API 之间交换。
    """

    id: Mapped[str] = mapped_column(
        String(36),

        primary_key=True,

        default=generate_uuid,

        nullable=False,
    )


# ============================================================
# 06. 时间戳 Mixin
# ============================================================

class TimestampMixin:
    """为模型提供创建时间和更新时间。"""

    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),

        default=utc_now,

        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),

        default=utc_now,

        onupdate=utc_now,

        nullable=False,
    )


# ============================================================
# 07. 逻辑删除 Mixin
# ============================================================

class SoftDeleteMixin:
    """
    可选逻辑删除能力。

    deleted_at 为 None：
        记录处于正常状态。

    deleted_at 不为 None：
        记录已经被逻辑删除。

    注意：
    本 Mixin 不自动过滤已删除记录。
    查询过滤由 Repository 层负责。
    """

    deleted_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime(),

        nullable=True,

        default=None,
    )

    @property
    def is_deleted(self) -> bool:
        """判断记录是否已经逻辑删除。"""

        return self.deleted_at is not None

    def soft_delete(self) -> None:
        """标记记录为已删除。"""

        if not self.is_deleted:
            self.deleted_at = utc_now()

    def restore(self) -> None:
        """恢复已经逻辑删除的记录。"""

        self.deleted_at = None


# ============================================================
# 08. 通用业务模型基类
# ============================================================

class BaseModel(
    UUIDMixin,
    TimestampMixin,
    Base,
):
    """
    ODGE 通用业务 ORM 模型。

    默认提供：
    1. id
    2. created_at
    3. updated_at

    不自动提供逻辑删除能力。
    """

    __abstract__ = True


# ============================================================
# 09. 可逻辑删除业务模型
# ============================================================

class SoftDeleteModel(
    SoftDeleteMixin,
    BaseModel,
):
    """
    支持逻辑删除的业务 ORM 模型。

    默认提供：
    1. id
    2. created_at
    3. updated_at
    4. deleted_at
    """

    __abstract__ = True
