
"""
ODGE 字段语义文档构建器。

将字段元数据、本体概念和 USTS 类型定义
转换成适合大语言模型推理的结构化文档。

重要安全原则：
不直接序列化整个 FieldProfile 对象，
而是通过字段白名单显式构造模型输入。

禁止发送：
- 原始患者记录
- 字段样本值
- 患者姓名和身份证号码等实际值
- 数据库连接信息
- 文件存储路径
"""

from pydantic import BaseModel
from pydantic import ConfigDict

from odge.matching.field_normalizer import (
    field_tokens,
)

from odge.semantic.type_system import (
    SemanticType,
    DEFAULT_TYPES,
)


class FieldSemanticDocument(BaseModel):
    """字段级语义文档。"""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    field_id: str
    field_name: str

    tokens: list[str]

    physical_type: str
    initial_semantic: str

    domain: str


def build_field_document(
    field,
    semantic,
    *,
    field_id: str,
    domain: str = "medical",
) -> FieldSemanticDocument:
    """
    构造单个字段的语义文档。

    field:
        现有 ODGE FieldProfile 对象。

    semantic:
        确定性语义分类器的初始识别结果。

    domain:
        业务领域提示，不能使用患者个人信息。
    """

    # 确认字段画像与语义结果属于同一个字段。
    if (
        field.ordinal != semantic.ordinal
        or field.name != semantic.name
    ):
        raise ValueError(
            "Field and semantic result mismatch"
        )

    # 不发送 field.model_dump()，
    # 防止画像中的样本值意外进入模型请求。
    return FieldSemanticDocument(
        field_id=field_id,
        field_name=field.name[:256],

        tokens=list(
            field_tokens(field.name[:256])
        )[:32],

        physical_type=str(
            field.inferred_type
        ),

        initial_semantic=str(
            semantic.kind
        ),

        domain=domain[:64],
    )


def build_concept_documents(
    snapshot,
) -> list[dict]:
    """
    构造本体概念文档。

    当前本体规模很小，允许完整发送概念列表。

    当本体扩展到数千或数万个概念时，
    应切换为 Embedding 候选召回，
    不应将完整本体直接放入 Prompt。
    """

    if len(snapshot.concepts) > 100:
        raise ValueError(
            "Ontology too large for direct LLM mapping"
        )

    documents = []

    for concept in snapshot.concepts:

        documents.append({
            "concept_id": concept.concept_id,
            "label": concept.label[:256],

            "aliases": [
                alias[:128]
                for alias in concept.aliases[:32]
            ],

            "semantic_type": str(
                concept.semantic_type
            ),

            "physical_types": sorted(
                str(item)
                for item in concept.physical_types
            ),

            "unit": concept.unit,
        })

    return documents


def build_usts_documents() -> list[dict]:
    """
    将统一语义类型系统转换为模型约束。

    模型只能选择当前 USTS 中存在的类型，
    不能自行创造新的语义类型。
    """

    documents = [
        {
            "kind": SemanticType.UNKNOWN.value,
            "description": "证据不足或语义未知",
            "physical_types": [],
        }
    ]

    for definition in DEFAULT_TYPES:

        documents.append({
            "kind": definition.kind.value,

            "aliases": list(
                definition.aliases
            ),

            "physical_types": sorted(
                definition.physical_types
            ),
        })

    return documents
