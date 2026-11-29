
"""
ODGE 项目数据模型。

Project 是数据治理业务的根实体。

负责：
1. 项目基本信息
2. 行业领域标识
3. 项目生命周期状态
4. 领域本体及版本绑定
5. 项目状态转换
6. 逻辑删除能力

设计原则：
1. 保持跨行业通用性
2. 不依赖 FastAPI
3. 不直接调用 KEE
4. 不直接执行数据治理任务
5. 不在 ORM 模型中管理数据库事务
"""

from enum import StrEnum
from typing import ClassVar

from sqlalchemy import (
    CheckConstraint,
    Enum as SAEnum,
    String,
    Text,
    UniqueConstraint,
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from infrastructure.database.base import (
    SoftDeleteModel,
)


# ============================================================
# 01. 项目状态枚举
# ============================================================

class ProjectStatus(StrEnum):
    """项目生命周期状态。"""

    DRAFT = "draft"

    ACTIVE = "active"

    PAUSED = "paused"

    ARCHIVED = "archived"


# ============================================================
# 02. 项目状态转换异常
# ============================================================

class ProjectStateError(ValueError):
    """项目状态转换不合法。"""


# ============================================================
# 03. 项目 ORM 模型
# ============================================================

class Project(SoftDeleteModel):
    """
    ODGE 数据治理项目。

    一个项目可以组织多个：
    1. 数据源
    2. 数据集
    3. 字段元数据
    4. 本体映射
    5. 治理规则
    6. 治理工作流
    7. 执行任务

    当前仅定义项目自身属性，
    后续逐步建立业务实体之间的关系。
    """

    __tablename__ = "projects"

    # --------------------------------------------------------
    # 数据库约束
    # --------------------------------------------------------

    __table_args__ = (
        UniqueConstraint("code"),

        CheckConstraint(
            "length(trim(code)) > 0",
            name="nonempty_code",
        ),

        CheckConstraint(
            "length(trim(name)) > 0",
            name="nonempty_name",
        ),

        CheckConstraint(
            "length(trim(domain)) > 0",
            name="nonempty_domain",
        ),

        CheckConstraint(
            """
            (
                ontology_id IS NULL
                AND ontology_version IS NULL
            )
            OR
            (
                ontology_id IS NOT NULL
                AND ontology_version IS NOT NULL
                AND length(trim(ontology_id)) > 0
                AND length(trim(ontology_version)) > 0
            )
            """,
            name="valid_ontology_binding",
        ),
    )

    # --------------------------------------------------------
    # 04. 项目基本信息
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
    # 05. 行业领域
    # --------------------------------------------------------

    domain: Mapped[str] = mapped_column(
        String(64),

        nullable=False,

        default="general",

        index=True,
    )

    # --------------------------------------------------------
    # 06. 项目状态
    # --------------------------------------------------------

    status: Mapped[ProjectStatus] = mapped_column(
        SAEnum(
            ProjectStatus,

            name="project_status",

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

        default=ProjectStatus.DRAFT,

        index=True,
    )

    # --------------------------------------------------------
    # 07. 领域本体绑定
    # --------------------------------------------------------

    ontology_id: Mapped[str | None] = mapped_column(
        String(128),

        nullable=True,

        default=None,
    )

    ontology_version: Mapped[str | None] = mapped_column(
        String(64),

        nullable=True,

        default=None,
    )

    # --------------------------------------------------------
    # 08. 合法状态转换规则
    # --------------------------------------------------------

    ALLOWED_TRANSITIONS: ClassVar[
        dict[ProjectStatus, frozenset[ProjectStatus]]
    ] = {
        ProjectStatus.DRAFT: frozenset({
            ProjectStatus.ACTIVE,
            ProjectStatus.ARCHIVED,
        }),

        ProjectStatus.ACTIVE: frozenset({
            ProjectStatus.PAUSED,
            ProjectStatus.ARCHIVED,
        }),

        ProjectStatus.PAUSED: frozenset({
            ProjectStatus.ACTIVE,
            ProjectStatus.ARCHIVED,
        }),

        ProjectStatus.ARCHIVED: frozenset(),
    }

    # --------------------------------------------------------
    # 09. 初始化项目
    # --------------------------------------------------------

    def __init__(
        self,
        **kwargs,
    ) -> None:
        """
        为新建 ORM 对象提供立即可用的业务默认值。

        SQLAlchemy mapped_column 的 default 通常在
        INSERT 时生效，因此这里显式初始化项目状态。
        """

        kwargs.setdefault(
            "status",
            ProjectStatus.DRAFT,
        )

        kwargs.setdefault(
            "domain",
            "general",
        )

        kwargs["status"] = ProjectStatus(
            kwargs["status"]
        )

        super().__init__(**kwargs)

    # --------------------------------------------------------
    # 10. 项目状态判断
    # --------------------------------------------------------

    @property
    def is_active(self) -> bool:
        """判断项目是否处于可运行状态。"""

        return (
            self.status == ProjectStatus.ACTIVE
            and not self.is_deleted
        )

    @property
    def is_archived(self) -> bool:
        """判断项目是否已经归档。"""

        return (
            self.status == ProjectStatus.ARCHIVED
        )

    @property
    def has_ontology(self) -> bool:
        """判断项目是否已经绑定本体及版本。"""

        return bool(
            self.ontology_id
            and self.ontology_version
        )

    # --------------------------------------------------------
    # 11. 状态转换检查
    # --------------------------------------------------------

    def can_transition_to(
        self,
        target_status: ProjectStatus,
    ) -> bool:
        """检查项目是否允许转换到目标状态。"""

        if self.is_deleted:
            return False

        target_status = ProjectStatus(target_status)

        current_status = ProjectStatus(self.status)

        if current_status == target_status:
            return True

        allowed = self.ALLOWED_TRANSITIONS.get(
            current_status,
            frozenset(),
        )

        return target_status in allowed

    # --------------------------------------------------------
    # 12. 执行状态转换
    # --------------------------------------------------------

    def transition_to(
        self,
        target_status: ProjectStatus,
    ) -> None:
        """执行合法的项目状态转换。"""

        target_status = ProjectStatus(target_status)

        if not self.can_transition_to(target_status):

            raise ProjectStateError(
                "Invalid project state transition"
            )

        self.status = target_status

    def activate(self) -> None:
        """激活项目或恢复暂停项目。"""

        self.transition_to(
            ProjectStatus.ACTIVE
        )

    def pause(self) -> None:
        """暂停项目。"""

        self.transition_to(
            ProjectStatus.PAUSED
        )

    def archive(self) -> None:
        """归档项目。"""

        self.transition_to(
            ProjectStatus.ARCHIVED
        )

    # --------------------------------------------------------
    # 13. 绑定领域本体
    # --------------------------------------------------------

    def bind_ontology(
        self,
        ontology_id: str,
        ontology_version: str,
    ) -> None:
        """
        绑定领域本体及其明确版本。

        当前仅允许草稿项目修改本体绑定。

        本方法不负责验证本体是否真实存在，
        本体存在性由 Service 层和 Ontology Provider
        共同验证。
        """

        if (
            self.is_deleted
            or self.status != ProjectStatus.DRAFT
        ):
            raise ProjectStateError(
                "Ontology binding requires a draft project"
            )

        ontology_id = ontology_id.strip()

        ontology_version = ontology_version.strip()

        if not ontology_id:
            raise ValueError(
                "Ontology ID must not be empty"
            )

        if not ontology_version:
            raise ValueError(
                "Ontology version must not be empty"
            )

        if len(ontology_id) > 128:
            raise ValueError(
                "Ontology ID is too long"
            )

        if len(ontology_version) > 64:
            raise ValueError(
                "Ontology version is too long"
            )

        self.ontology_id = ontology_id

        self.ontology_version = ontology_version

    # --------------------------------------------------------
    # 14. 解除领域本体绑定
    # --------------------------------------------------------

    def unbind_ontology(self) -> None:
        """解除草稿项目的本体绑定。"""

        if (
            self.is_deleted
            or self.status != ProjectStatus.DRAFT
        ):
            raise ProjectStateError(
                "Ontology unbinding requires a draft project"
            )

        self.ontology_id = None

        self.ontology_version = None

    # --------------------------------------------------------
    # 15. 对象表示
    # --------------------------------------------------------

    def __repr__(self) -> str:
        """避免在对象表示中输出业务描述等信息。"""

        return (
            f"<Project("
            f"id={self.id!r}, "
            f"status={self.status!r}"
            f")>"
        )
