
"""
ODGE 数据源模型。

负责：
1. 统一数据源类型定义
2. 数据源与项目关联
3. 数据源连接配置
4. 凭据引用管理
5. 数据源连接状态
6. 连接检查结果记录
7. 逻辑删除

设计原则：
1. 不依赖具体数据连接器
2. 不直接建立外部数据库连接
3. 不保存明文密码或 API Key
4. 不直接读取原始数据
5. 不在 ORM 模型中管理事务
"""

from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Enum as SAEnum,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
)

from sqlalchemy.ext.mutable import MutableDict

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from infrastructure.database.base import (
    SoftDeleteModel,
    UTCDateTime,
    utc_now,
)

from datetime import datetime


# ============================================================
# 01. 数据源类别
# ============================================================

class SourceCategory(StrEnum):
    """数据源大类。"""

    FILE = "file"

    DATABASE = "database"

    API = "api"

    STORAGE = "storage"


# ============================================================
# 02. 数据源类型
# ============================================================

class SourceType(StrEnum):
    """ODGE 支持描述的数据源类型。"""

    # 文件型数据源

    CSV = "csv"

    EXCEL = "excel"

    JSON = "json"

    JSONL = "jsonl"

    PARQUET = "parquet"

    # 数据库型数据源

    SQLITE = "sqlite"

    MYSQL = "mysql"

    POSTGRESQL = "postgresql"

    CLICKHOUSE = "clickhouse"

    # API 型数据源

    REST_API = "rest_api"

    # 存储型数据源

    OBJECT_STORAGE = "object_storage"

    ICEBERG = "iceberg"


# ============================================================
# 03. 数据源类型与类别映射
# ============================================================

SOURCE_CATEGORY_MAP: dict[
    SourceType,
    SourceCategory,
] = {
    SourceType.CSV: SourceCategory.FILE,

    SourceType.EXCEL: SourceCategory.FILE,

    SourceType.JSON: SourceCategory.FILE,

    SourceType.JSONL: SourceCategory.FILE,

    SourceType.PARQUET: SourceCategory.FILE,

    SourceType.SQLITE: SourceCategory.DATABASE,

    SourceType.MYSQL: SourceCategory.DATABASE,

    SourceType.POSTGRESQL: SourceCategory.DATABASE,

    SourceType.CLICKHOUSE: SourceCategory.DATABASE,

    SourceType.REST_API: SourceCategory.API,

    SourceType.OBJECT_STORAGE: SourceCategory.STORAGE,

    SourceType.ICEBERG: SourceCategory.STORAGE,
}


# ============================================================
# 04. 数据源连接状态
# ============================================================

class SourceStatus(StrEnum):
    """最近一次连接检查及启停状态。"""

    PENDING = "pending"

    CONNECTED = "connected"

    ERROR = "error"

    DISABLED = "disabled"


class SourceStateError(ValueError):
    """数据源状态不允许执行当前操作。"""


# ============================================================
# 05. 非敏感连接配置校验
# ============================================================

# 首期仅允许明确列出的非敏感配置项。
# 不允许任意 DSN、URL、Headers 或嵌套字典。

CONFIG_ALLOWED_KEYS: dict[
    SourceType,
    frozenset[str],
] = {
    SourceType.CSV: frozenset({
        "encoding",
        "delimiter",
        "has_header",
        "quote_char",
        "skip_rows",
    }),

    SourceType.EXCEL: frozenset({
        "sheet_name",
        "sheet_index",
        "header_row",
        "skip_rows",
    }),

    SourceType.JSON: frozenset({
        "encoding",
        "record_path",
    }),

    SourceType.JSONL: frozenset({
        "encoding",
    }),

    SourceType.PARQUET: frozenset(),

    SourceType.SQLITE: frozenset({
        "read_only",
    }),

    SourceType.MYSQL: frozenset({
        "host",
        "port",
        "database",
        "ssl",
    }),

    SourceType.POSTGRESQL: frozenset({
        "host",
        "port",
        "database",
        "ssl",
    }),

    SourceType.CLICKHOUSE: frozenset({
        "host",
        "port",
        "database",
        "secure",
    }),

    SourceType.REST_API: frozenset({
        "timeout_seconds",
        "page_size",
    }),

    SourceType.OBJECT_STORAGE: frozenset({
        "bucket",
        "region",
        "prefix",
    }),

    SourceType.ICEBERG: frozenset({
        "catalog",
        "namespace",
        "table",
    }),
}


def validate_connection_config(
    source_type: SourceType,
    config: dict[str, Any],
) -> dict[str, Any]:
    """
    校验非敏感连接配置。

    当前仅检查：
    1. 配置项白名单
    2. 基础数据类型
    3. 常见参数范围

    具体连接器仍需实现自己的参数校验。
    """

    if not isinstance(config, dict):

        raise ValueError(
            "Connection config must be a dictionary"
        )

    source_type = SourceType(source_type)

    allowed_keys = CONFIG_ALLOWED_KEYS[source_type]

    result: dict[str, Any] = {}

    for key, value in config.items():

        if key not in allowed_keys:

            raise ValueError(
                "Unsupported connection config key"
            )

        if type(value) not in (
            str,
            int,
            float,
            bool,
        ):

            raise ValueError(
                "Unsupported connection config value"
            )

        if isinstance(value, str):

            if len(value) > 1024:

                raise ValueError(
                    "Connection config value is too long"
                )

        if key == "port":

            if (
                type(value) is not int
                or not 1 <= value <= 65535
            ):

                raise ValueError(
                    "Invalid database port"
                )

        if key in {
            "skip_rows",
            "sheet_index",
            "header_row",
        }:

            if (
                type(value) is not int
                or value < 0
            ):

                raise ValueError(
                    "Invalid non-negative integer"
                )

        if key == "page_size":

            if (
                type(value) is not int
                or value <= 0
            ):

                raise ValueError(
                    "Invalid page size"
                )

        if key in {
            "has_header",
            "read_only",
            "ssl",
            "secure",
        }:

            if type(value) is not bool:

                raise ValueError(
                    "Invalid boolean config value"
                )

        if key in {
            "delimiter",
            "quote_char",
        }:

            if (
                not isinstance(value, str)
                or len(value) != 1
            ):

                raise ValueError(
                    "Invalid single-character config value"
                )

        result[key] = value

    return result


# ============================================================
# 06. DataSource ORM 模型
# ============================================================

class DataSource(SoftDeleteModel):
    """统一数据源元数据模型。"""

    __tablename__ = "data_sources"

    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "code",
        ),

        CheckConstraint(
            "length(trim(code)) > 0",
            name="nonempty_code",
        ),

        CheckConstraint(
            "length(trim(name)) > 0",
            name="nonempty_name",
        ),
    )

    # --------------------------------------------------------
    # 07. 项目关联
    # --------------------------------------------------------

    project_id: Mapped[str] = mapped_column(
        String(36),

        ForeignKey(
            "projects.id",
            ondelete="RESTRICT",
        ),

        nullable=False,

        index=True,
    )

    # --------------------------------------------------------
    # 08. 数据源基本信息
    # --------------------------------------------------------

    code: Mapped[str] = mapped_column(
        String(64),

        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(200),

        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,

        nullable=True,

        default=None,
    )

    # --------------------------------------------------------
    # 09. 数据源类型
    # --------------------------------------------------------

    source_type: Mapped[SourceType] = mapped_column(
        SAEnum(
            SourceType,

            name="source_type",

            native_enum=False,

            create_constraint=True,

            validate_strings=True,

            values_callable=lambda enum_class: [
                item.value
                for item in enum_class
            ],

            length=32,
        ),

        nullable=False,

        index=True,
    )

    # --------------------------------------------------------
    # 10. 数据源状态
    # --------------------------------------------------------

    status: Mapped[SourceStatus] = mapped_column(
        SAEnum(
            SourceStatus,

            name="source_status",

            native_enum=False,

            create_constraint=True,

            validate_strings=True,

            values_callable=lambda enum_class: [
                item.value
                for item in enum_class
            ],

            length=20,
        ),

        nullable=False,

        default=SourceStatus.PENDING,

        index=True,
    )

    # --------------------------------------------------------
    # 11. 数据源连接配置
    # --------------------------------------------------------

    connection_config: Mapped[
        dict[str, Any]
    ] = mapped_column(
        MutableDict.as_mutable(JSON),

        nullable=False,

        default=dict,
    )

    # 仅保存凭据引用，不保存真实凭据

    credential_ref: Mapped[
        str | None
    ] = mapped_column(
        String(200),

        nullable=True,

        default=None,
    )

    # 内部存储地址，不是公开访问 URL

    storage_uri: Mapped[
        str | None
    ] = mapped_column(
        Text,

        nullable=True,

        default=None,
    )

    schema_name: Mapped[
        str | None
    ] = mapped_column(
        String(128),

        nullable=True,

        default=None,
    )

    # --------------------------------------------------------
    # 12. 连接检查记录
    # --------------------------------------------------------

    last_checked_at: Mapped[
        datetime | None
    ] = mapped_column(
        UTCDateTime(),

        nullable=True,

        default=None,
    )

    last_connected_at: Mapped[
        datetime | None
    ] = mapped_column(
        UTCDateTime(),

        nullable=True,

        default=None,
    )

    error_code: Mapped[
        str | None
    ] = mapped_column(
        String(64),

        nullable=True,

        default=None,
    )

    # --------------------------------------------------------
    # 13. 初始化
    # --------------------------------------------------------

    def __init__(
        self,
        **kwargs: Any,
    ) -> None:

        if "source_type" not in kwargs:

            raise ValueError(
                "Source type is required"
            )

        source_type = SourceType(
            kwargs["source_type"]
        )

        kwargs["source_type"] = source_type

        kwargs.setdefault(
            "status",
            SourceStatus.PENDING,
        )

        kwargs["status"] = SourceStatus(
            kwargs["status"]
        )

        kwargs["connection_config"] = (
            validate_connection_config(
                source_type,
                kwargs.get(
                    "connection_config",
                    {},
                ),
            )
        )

        super().__init__(**kwargs)

    # --------------------------------------------------------
    # 14. 数据源类别判断
    # --------------------------------------------------------

    @property
    def category(self) -> SourceCategory:
        """根据数据源类型推导类别。"""

        return SOURCE_CATEGORY_MAP[
            SourceType(self.source_type)
        ]

    @property
    def is_file_source(self) -> bool:

        return self.category == SourceCategory.FILE

    @property
    def is_database_source(self) -> bool:

        return self.category == SourceCategory.DATABASE

    @property
    def is_enabled(self) -> bool:

        return (
            not self.is_deleted
            and self.status != SourceStatus.DISABLED
        )

    @property
    def is_connected(self) -> bool:
        """最近一次连接检查是否成功。"""

        return (
            self.is_enabled
            and self.status == SourceStatus.CONNECTED
        )

    # --------------------------------------------------------
    # 15. 更新连接配置
    # --------------------------------------------------------

    def update_connection_config(
        self,
        config: dict[str, Any],
    ) -> None:

        if self.is_deleted:

            raise SourceStateError(
                "Deleted source cannot be modified"
            )

        self.connection_config = (
            validate_connection_config(
                SourceType(self.source_type),
                config,
            )
        )

        # 配置变化后需要重新检查连接

        if self.status != SourceStatus.DISABLED:

            self.status = SourceStatus.PENDING

        self.error_code = None

        self.last_checked_at = None

        self.last_connected_at = None

    # --------------------------------------------------------
    # 16. 连接检查成功
    # --------------------------------------------------------

    def mark_connected(self) -> None:

        if not self.is_enabled:

            raise SourceStateError(
                "Disabled source cannot be connected"
            )

        now = utc_now()

        self.status = SourceStatus.CONNECTED

        self.last_checked_at = now

        self.last_connected_at = now

        self.error_code = None

    # --------------------------------------------------------
    # 17. 连接检查失败
    # --------------------------------------------------------

    def mark_error(
        self,
        error_code: str,
    ) -> None:

        if not self.is_enabled:

            raise SourceStateError(
                "Disabled source cannot be checked"
            )

        error_code = error_code.strip()

        if (
            not error_code
            or len(error_code) > 64
            or not all(
                char.isascii()
                and (
                    char.isalnum()
                    or char in "-_"
                )
                for char in error_code
            )
        ):

            raise ValueError(
                "Invalid source error code"
            )

        self.status = SourceStatus.ERROR

        self.last_checked_at = utc_now()

        self.error_code = error_code

    # --------------------------------------------------------
    # 18. 禁用数据源
    # --------------------------------------------------------

    def disable(self) -> None:

        if self.is_deleted:

            raise SourceStateError(
                "Deleted source cannot be modified"
            )

        self.status = SourceStatus.DISABLED

    # --------------------------------------------------------
    # 19. 启用数据源
    # --------------------------------------------------------

    def enable(self) -> None:

        if self.is_deleted:

            raise SourceStateError(
                "Deleted source cannot be enabled"
            )

        if self.status == SourceStatus.DISABLED:

            self.status = SourceStatus.PENDING

            self.error_code = None

    # --------------------------------------------------------
    # 20. 对象表示
    # --------------------------------------------------------

    def __repr__(self) -> str:

        return (
            f"<DataSource("
            f"id={self.id!r}, "
            f"type={self.source_type!r}, "
            f"status={self.status!r}"
            f")>"
        )
