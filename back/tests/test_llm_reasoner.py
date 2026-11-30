
"""
ODGE V5 大模型语义推理专项测试。

使用模拟模型服务验证：
- 正确模型输出
- 本体幻觉拦截
- 物理类型冲突
- 语义类型冲突
- 高不确定性拒识
- 字段 ID 错误
- 非法 JSON Schema
- 批量字段遗漏
- 未知字段处理
- V5 与现有 SIR 的兼容性

所有测试均不调用真实 API。
"""

from pathlib import Path

import pytest

from odge.ontology.concepts import (
    OntologySnapshot,
)

from odge.semantic.semantic_document import (
    FieldSemanticDocument,
)

from odge.semantic.llm_reasoner import (
    SemanticReasoner,
    SemanticPrediction,
)

from odge.ontology.alignment_v5 import (
    OntologyAlignerV5,
)

from odge.sir.types import MappingStatus

from benchmarks.compare_versions import evaluate


class MockProvider:
    """模拟大模型服务，避免网络请求。"""

    def __init__(self, response):

        self.response = response
        self.calls = 0
        self.last_payload = None

    def complete_json(
        self,
        system_prompt,
        payload,
    ):

        self.calls += 1
        self.last_payload = payload

        return self.response


@pytest.fixture
def snapshot():
    """加载实际工程使用的医疗本体。"""

    path = (
        Path(__file__).resolve().parents[1]
        / "examples"
        / "medical-ontology.json"
    )

    return OntologySnapshot.model_validate_json(
        path.read_bytes()
    )


def document(
    *,
    field_id="f0",
    physical_type="decimal",
):
    """构造标准字段语义文档。"""

    return FieldSemanticDocument(
        field_id=field_id,
        field_name="serum_afp",
        tokens=["serum", "afp"],
        physical_type=physical_type,
        initial_semantic="unknown",
        domain="medical",
    )


def prediction(
    *,
    field_id="f0",
    concept_id="medical.afp",
    semantic_type="lab_measurement",
    uncertainty="low",
):
    """构造标准模型推理结果。"""

    return {
        "field_id": field_id,
        "semantic_type": semantic_type,
        "concept_id": concept_id,
        "uncertainty": uncertainty,
        "reason": "Synthetic test evidence",
    }


def reason(
    snapshot,
    response,
    documents=None,
):
    """执行一次模拟推理。"""

    provider = MockProvider(response)

    reasoner = SemanticReasoner(
        provider,
        snapshot,
    )

    result = reasoner.reason(
        documents or [document()]
    )

    return result, reasoner, provider


def test_valid_mapping(snapshot):

    results, _, _ = reason(
        snapshot,
        {
            "results": [prediction()]
        },
    )

    assert (
        results["f0"].concept_id
        == "medical.afp"
    )


def test_hallucinated_concept(snapshot):

    # 模型虚构不存在的本体概念。
    results, engine, _ = reason(
        snapshot,
        {
            "results": [
                prediction(
                    concept_id="medical.fake"
                )
            ]
        },
    )

    assert results["f0"].concept_id is None
    assert engine.validation_rejections == 1


def test_physical_constraint(snapshot):

    # AFP 数值概念不能映射到非数值文本。
    results, _, _ = reason(
        snapshot,
        {
            "results": [prediction()]
        },
        [
            document(
                physical_type="string"
            )
        ],
    )

    assert results["f0"].concept_id is None


def test_semantic_constraint(snapshot):

    # 模型给出的语义类型与目标概念不一致。
    results, _, _ = reason(
        snapshot,
        {
            "results": [
                prediction(
                    semantic_type="measurement"
                )
            ]
        },
    )

    assert results["f0"].concept_id is None


def test_high_uncertainty(snapshot):

    results, _, _ = reason(
        snapshot,
        {
            "results": [
                prediction(
                    uncertainty="high"
                )
            ]
        },
    )

    assert results["f0"].concept_id is None


def test_invalid_field_id(snapshot):

    results, _, _ = reason(
        snapshot,
        {
            "results": [
                prediction(
                    field_id="f999"
                )
            ]
        },
    )

    assert results["f0"].concept_id is None


def test_invalid_semantic_type(snapshot):

    results, _, _ = reason(
        snapshot,
        {
            "results": [
                prediction(
                    semantic_type="invented_type"
                )
            ]
        },
    )

    assert results["f0"].concept_id is None


def test_invalid_response_schema(snapshot):

    results, _, _ = reason(
        snapshot,
        {
            "unexpected": "invalid"
        },
    )

    assert results["f0"].concept_id is None


def test_duplicate_field_ids(snapshot):

    results, _, _ = reason(
        snapshot,
        {
            "results": [
                prediction(),
                prediction(),
            ]
        },
    )

    assert results["f0"].concept_id is None


def test_missing_batch_field(snapshot):

    results, _, _ = reason(
        snapshot,
        {
            "results": [
                prediction()
            ]
        },
        [
            document(field_id="f0"),
            document(field_id="f1"),
        ],
    )

    # 整批 ID 不一致时保守拒识。
    assert results["f0"].concept_id is None
    assert results["f1"].concept_id is None


def test_no_raw_values_in_payload(snapshot):

    _, _, provider = reason(
        snapshot,
        {
            "results": [prediction()]
        },
    )

    # 模型输入必须严格使用元数据白名单。
    assert set(
        provider.last_payload["fields"][0]
    ) == {
        "field_id",
        "field_name",
        "tokens",
        "physical_type",
        "initial_semantic",
        "domain",
    }


def test_unknown_field(snapshot):

    results, _, _ = reason(
        snapshot,
        {
            "results": [
                prediction(
                    semantic_type="unknown",
                    concept_id=None,
                    uncertainty="high",
                )
            ]
        },
    )

    assert results["f0"].concept_id is None
    assert results["f0"].semantic_type == "unknown"


def test_v5_model_mapping(snapshot):

    # 验证模型结果能够通过现有 SIR 接口。
    cases = [
        (
            "serum_afp",
            "12.5",
            "lab_measurement",
            "medical.afp",
        ),
        (
            "opaque_xyz",
            "abc",
            "unknown",
            None,
        ),
    ]

    predictions = {
        "f0": SemanticPrediction.model_validate(
            prediction()
        )
    }

    aligner = OntologyAlignerV5(
        snapshot,
        predictions,
    )

    report = evaluate(
        cases,
        aligner,
    )

    assert (
        report["cases"][0]["concept"]
        == "medical.afp"
    )

    assert (
        report["cases"][0]["status"]
        == MappingStatus.PROPOSED
    )

    assert report["cases"][1]["concept"] is None


def test_v5_preserves_baseline(snapshot):

    # 已有确定性映射不能被模型错误覆盖。
    cases = [
        (
            "patient_id",
            "P100",
            "person_identifier",
            "medical.patient_id",
        ),
        (
            "opaque_xyz",
            "abc",
            "unknown",
            None,
        ),
    ]

    aligner = OntologyAlignerV5(
        snapshot,
        {
            "f0": SemanticPrediction.model_validate(
                prediction()
            )
        },
    )

    report = evaluate(
        cases,
        aligner,
    )

    assert (
        report["cases"][0]["concept"]
        == "medical.patient_id"
    )
