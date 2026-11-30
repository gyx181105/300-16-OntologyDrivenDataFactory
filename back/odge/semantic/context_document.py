
"""
ODGE V5.2 上下文增强语义文档。

本模块将：
- 字段元数据
- 数据画像摘要
- 数据表结构
- FCG 邻域证据

统一组织成大模型推理输入。

安全原则：
禁止直接序列化整个画像对象。
只允许经过白名单选择的统计特征。
"""

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)

from odge.context.builder import build_graph

from odge.context.features import (
    context_features,
)

from odge.context.neighborhood import (
    NeighborhoodIndex,
    NeighborEvidence,
)

from odge.semantic.classifier import (
    SemanticClassifier,
)

from odge.semantic.semantic_document import (
    FieldSemanticDocument,
    build_field_document,
)


DOCUMENT_VERSION = "context-document-0.1.0"


class ProfileEvidence(BaseModel):
    """离散化数据画像，不包含原始数据值。"""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    available: bool

    sample_size_bucket: str

    null_ratio: float | None = None

    distinct_ratio: float | None = None

    type_confidence: float | None = None


class TableEvidence(BaseModel):
    """数据表结构上下文。"""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    table_name: str

    field_count: int

    nearby_fields: list[str] = Field(
        default_factory=list,
        max_length=12,
    )


class ContextSemanticDocument(
    FieldSemanticDocument
):
    """
    V5.2 语义文档。

    继承 V5.1 文档协议，
    保持原有字段和类型兼容。
    """

    document_version: str = DOCUMENT_VERSION

    profile: ProfileEvidence

    table: TableEvidence

    neighbors: list[NeighborEvidence] = Field(
        default_factory=list,
        max_length=16,
    )


def sample_bucket(count: int) -> str:
    """避免直接暴露精确样本数量。"""

    if count < 20:
        return "insufficient"

    if count < 100:
        return "20-99"

    if count < 1000:
        return "100-999"

    return "1000+"


def build_profile_evidence(
    field,
    *,
    minimum_samples: int = 20,
) -> ProfileEvidence:
    """
    提取安全画像摘要。

    小样本统计容易产生误导，
    因此低于最小样本量时不发送比例。
    """

    if minimum_samples < 20:
        raise ValueError(
            "Minimum samples must be at least 20"
        )

    stats = field.statistics

    count = stats.sample_count

    bucket = sample_bucket(count)

    if count < minimum_samples:

        return ProfileEvidence(
            available=False,
            sample_size_bucket=bucket,
        )

    non_null = max(
        0,
        count - stats.null_count,
    )

    distinct_ratio = (
        min(
            1.0,
            stats.distinct_count / non_null,
        )
        if non_null
        else None
    )

    # 比例离散化到0.1，
    # 不暴露精确统计值。
    return ProfileEvidence(
        available=True,

        sample_size_bucket=bucket,

        null_ratio=round(
            stats.null_ratio,
            1,
        ),

        distinct_ratio=(
            round(distinct_ratio, 1)
            if distinct_ratio is not None
            else None
        ),

        type_confidence=round(
            field.type_confidence,
            1,
        ),
    )


def build_context_documents(
    profile,
    *,
    table_name: str,
    domain: str = "medical",
    neighbor_limit: int = 6,
    window_size: int = 4,
) -> list[ContextSemanticDocument]:
    """
    构造整张表的上下文语义文档。

    每张表独立构建 FCG。
    不允许跨表同名字段自动传播业务语义。

    当前 table_name 必须由调用方提供
    已授权、可用于模型推理的表名。
    """

    if not 0 <= window_size <= 6:
        raise ValueError(
            "Invalid context window"
        )

    fields = sorted(
        profile.fields,
        key=lambda field: field.ordinal,
    )

    classifier = SemanticClassifier()

    # 第一阶段：独立字段语义识别。
    first = {
        field.ordinal:
            classifier.recognize(field)

        for field in fields
    }

    # 第二阶段：构建表内结构图谱。
    graph = build_graph(profile)

    context = context_features(
        graph,
        first,
    )

    # 第三阶段：复用现有上下文分类能力。
    semantics = {
        field.ordinal:
            classifier.recognize(
                field,
                context=context.get(
                    field.ordinal
                ),
            )

        for field in fields
    }

    neighborhood = NeighborhoodIndex(
        graph,
        semantics,
    )

    documents = []

    for index, field in enumerate(fields):

        base = build_field_document(
            field,

            semantics[field.ordinal],

            field_id=f"f{field.ordinal}",

            domain=domain,
        )

        # 只提取有界窗口。
        # 不把整张15400字段的宽表
        # 重复发送给每个字段。
        start = max(
            0,
            index - window_size,
        )

        end = min(
            len(fields),
            index + window_size + 1,
        )

        nearby = [
            item.name[:128]

            for item in fields[start:end]

            if item.ordinal != field.ordinal
        ]

        documents.append(
            ContextSemanticDocument(

                **base.model_dump(),

                profile=build_profile_evidence(
                    field
                ),

                table=TableEvidence(
                    table_name=table_name[:128],

                    field_count=len(fields),

                    nearby_fields=nearby,
                ),

                neighbors=neighborhood.neighbors(
                    field.ordinal,

                    limit=neighbor_limit,
                ),
            )
        )

    return documents
