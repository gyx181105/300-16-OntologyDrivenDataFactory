
"""
ODGE V5.1 双通道语义推理专项测试。

重点验证：
1. 本体缺失不影响通用语义分类。
2. 本体高不确定性不影响合法语义。
3. 语义高不确定性必须阻止本体映射。
4. 虚构本体概念必须被拦截。
5. 物理类型硬约束继续有效。
6. 已有确定性映射不能被覆盖。
7. 双通道结果兼容现有 SIR。
8. 批量字段 ID 必须保持一致。

所有测试使用 Mock Provider，
不会产生真实 API 请求和费用。
"""

from pathlib import Path

import pytest

from benchmarks.compare_versions import evaluate

from odge.ontology.concepts import (
    OntologySnapshot,
)

from odge.ontology.alignment_v51 import (
    OntologyAlignerV51,
)

from odge.semantic.semantic_document import (
    FieldSemanticDocument,
)

from odge.semantic.dual_reasoner import (
    DualPrediction,
    DualSemanticReasoner,
)


class MockProvider:
    """模拟模型服务。"""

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
    """加载实际项目使用的医疗本体。"""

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
    field_name="device_id",
    physical_type="string",
):
    """构造模拟字段语义文档。"""

    return FieldSemanticDocument(
        field_id=field_id,
        field_name=field_name,

        tokens=field_name.split("_"),

        physical_type=physical_type,

        initial_semantic="unknown",

        domain="medical",
    )


def prediction(
    *,
    field_id="f0",

    semantic_type="identifier",
    semantic_uncertainty="low",

    concept_id=None,
    ontology_uncertainty="high",
):
    """构造标准双通道模型输出。"""

    return {
        "field_id": field_id,

        "semantic": {
            "semantic_type": semantic_type,

            "uncertainty":
                semantic_uncertainty,

            "reason":
                "Synthetic semantic evidence",
        },

        "ontology": {
            "concept_id": concept_id,

            "uncertainty":
                ontology_uncertainty,

            "reason":
                "Synthetic ontology evidence",
        },
    }


def reason(
    snapshot,
    response,
    documents=None,
):
    """执行模拟模型推理。"""

    provider = MockProvider(response)

    engine = DualSemanticReasoner(
        provider,
        snapshot,
    )

    results = engine.reason(
        documents or [document()]
    )

    return results, engine, provider


def test_semantic_without_ontology(snapshot):
    """
    核心回归测试。

    本体没有设备编号概念，
    但设备编号仍应识别为 identifier。
    """

    results, _, _ = reason(
        snapshot,
        {
            "results": [prediction()]
        },
    )

    result = results["f0"]

    assert (
        result.semantic.semantic_type
        == "identifier"
    )

    assert result.ontology.concept_id is None


def test_date_without_ontology(snapshot):

    results, _, _ = reason(
        snapshot,
        {
            "results": [
                prediction(
                    semantic_type="date"
                )
            ]
        },
        [
            document(
                field_name="discharge_date",
                physical_type="date",
            )
        ],
    )

    assert (
        results["f0"].semantic.semantic_type
        == "date"
    )

    assert (
        results["f0"].ontology.concept_id
        is None
    )


def test_valid_dual_mapping(snapshot):

    results, _, _ = reason(
        snapshot,
        {
            "results": [
                prediction(
                    semantic_type="lab_measurement",

                    concept_id="medical.afp",

                    ontology_uncertainty="low",
                )
            ]
        },
        [
            document(
                field_name="serum_afp",
                physical_type="decimal",
            )
        ],
    )

    assert (
        results["f0"].semantic.semantic_type
        == "lab_measurement"
    )

    assert (
        results["f0"].ontology.concept_id
        == "medical.afp"
    )


def test_ontology_high_uncertainty(snapshot):
    """本体高不确定性不能删除合法语义。"""

    results, _, _ = reason(
        snapshot,
        {
            "results": [
                prediction(
                    semantic_type="person_identifier",

                    concept_id="medical.patient_id",

                    ontology_uncertainty="high",
                )
            ]
        },
    )

    assert (
        results["f0"].semantic.semantic_type
        == "person_identifier"
    )

    assert (
        results["f0"].ontology.concept_id
        is None
    )


def test_semantic_high_uncertainty(snapshot):
    """语义不明确时，不允许本体映射。"""

    results, _, _ = reason(
        snapshot,
        {
            "results": [
                prediction(
                    semantic_type="person_identifier",

                    semantic_uncertainty="high",

                    concept_id="medical.patient_id",

                    ontology_uncertainty="low",
                )
            ]
        },
    )

    assert (
        results["f0"].semantic.semantic_type
        == "unknown"
    )

    assert (
        results["f0"].ontology.concept_id
        is None
    )


def test_hallucinated_ontology(snapshot):
    """虚构概念被拒绝，但合法语义保留。"""

    results, engine, _ = reason(
        snapshot,
        {
            "results": [
                prediction(
                    concept_id="medical.fake",

                    ontology_uncertainty="low",
                )
            ]
        },
    )

    assert (
        results["f0"].semantic.semantic_type
        == "identifier"
    )

    assert (
        results["f0"].ontology.concept_id
        is None
    )

    assert (
        engine.rejections[
            "unknown_ontology_concept"
        ] == 1
    )


def test_ontology_semantic_conflict(snapshot):
    """设备编号不能映射到患者编号。"""

    results, _, _ = reason(
        snapshot,
        {
            "results": [
                prediction(
                    semantic_type="identifier",

                    concept_id="medical.patient_id",

                    ontology_uncertainty="low",
                )
            ]
        },
    )

    assert (
        results["f0"].semantic.semantic_type
        == "identifier"
    )

    assert (
        results["f0"].ontology.concept_id
        is None
    )


def test_physical_constraint(snapshot):
    """非数值文本不能映射为 AFP 数值。"""

    results, _, _ = reason(
        snapshot,
        {
            "results": [
                prediction(
                    semantic_type="lab_measurement",

                    concept_id="medical.afp",

                    ontology_uncertainty="low",
                )
            ]
        },
        [
            document(
                field_name="afp_note",
                physical_type="string",
            )
        ],
    )

    assert (
        results["f0"].semantic.semantic_type
        == "unknown"
    )

    assert (
        results["f0"].ontology.concept_id
        is None
    )


def test_invalid_semantic_type(snapshot):

    results, _, _ = reason(
        snapshot,
        {
            "results": [
                prediction(
                    semantic_type="fake_type"
                )
            ]
        },
    )

    assert (
        results["f0"].semantic.semantic_type
        == "unknown"
    )


def test_duplicate_ids(snapshot):

    results, _, _ = reason(
        snapshot,
        {
            "results": [
                prediction(),
                prediction(),
            ]
        },
    )

    assert (
        results["f0"].semantic.semantic_type
        == "unknown"
    )


def test_missing_field(snapshot):

    results, _, _ = reason(
        snapshot,
        {
            "results": [prediction()]
        },
        [
            document(field_id="f0"),
            document(field_id="f1"),
        ],
    )

    assert (
        results["f0"].semantic.semantic_type
        == "unknown"
    )

    assert (
        results["f1"].semantic.semantic_type
        == "unknown"
    )


def test_extra_field(snapshot):

    results, _, _ = reason(
        snapshot,
        {
            "results": [
                prediction(),

                prediction(
                    field_id="unexpected"
                ),
            ]
        },
    )

    assert (
        results["f0"].semantic.semantic_type
        == "unknown"
    )


def test_payload_contains_only_metadata(snapshot):

    _, _, provider = reason(
        snapshot,
        {
            "results": [prediction()]
        },
    )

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


def test_v51_semantic_only(snapshot):
    """
    端到端回归测试。

    验证 V5.1 最终 SIR 能保留
    无本体概念的通用语义分类。
    """

    cases = [
        (
            "device_id",
            "DEV001",
            "identifier",
            None,
        )
    ]

    predictions = {
        "f0": DualPrediction.model_validate(
            prediction()
        )
    }

    aligner = OntologyAlignerV51(
        snapshot,
        predictions,
    )

    report = evaluate(
        cases,
        aligner,
    )

    row = report["cases"][0]

    assert row["semantic"] == "identifier"

    assert row["concept"] is None

    assert row["status"] == "unmapped"

    assert (
        aligner.decision_trace[
            "f0"
        ]["decision_reason"]

        == "semantic_only_accepted"
    )


def test_v51_preserves_mapping(snapshot):

    cases = [
        (
            "patient_id",
            "P001",
            "person_identifier",
            "medical.patient_id",
        )
    ]

    aligner = OntologyAlignerV51(
        snapshot,
        {
            "f0": DualPrediction.model_validate(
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


def test_v51_positive_mapping(snapshot):

    cases = [
        (
            "serum_afp",
            "12.5",
            "lab_measurement",
            "medical.afp",
        )
    ]

    predictions = {
        "f0": DualPrediction.model_validate(
            prediction(
                semantic_type="lab_measurement",

                concept_id="medical.afp",

                ontology_uncertainty="low",
            )
        )
    }

    aligner = OntologyAlignerV51(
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
        report["cases"][0]["semantic"]
        == "lab_measurement"
    )


def test_v51_direct_invalid_prediction(snapshot):
    """
    即使绕过上游 Reasoner，
    Aligner 也不能接受物理类型不兼容的预测。
    """

    cases = [
        (
            "afp_note",
            "not measured",
            "unknown",
            None,
        )
    ]

    predictions = {
        "f0": DualPrediction.model_validate(
            prediction(
                semantic_type="lab_measurement",

                concept_id="medical.afp",

                ontology_uncertainty="low",
            )
        )
    }

    aligner = OntologyAlignerV51(
        snapshot,
        predictions,
    )

    report = evaluate(
        cases,
        aligner,
    )

    assert (
        report["cases"][0]["concept"]
        is None
    )
