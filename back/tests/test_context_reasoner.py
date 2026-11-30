
"""
ODGE V5.2 上下文推理专项测试。

所有测试均使用本地合成数据和 Mock Provider，
不调用真实 DeepSeek API。
"""

import json

from pathlib import Path

import pytest

from benchmarks.context_dataset import (
    build_context_tables,
)

from benchmarks.compare_context_v52 import (
    prepare_table,
    ablate,
    evaluate_variant,
)

from odge.ontology.concepts import (
    OntologySnapshot,
)

from odge.semantic.context_reasoner import (
    ContextProvider,
    ContextSemanticReasoner,
)

from odge.semantic.context_document import (
    build_context_documents,
)

from odge.profiling.profiler import (
    profile_fields,
)


class MockProvider:
    """模拟双通道模型服务。"""

    def __init__(self):

        self.calls = 0

        self.last_payload = None

        self.last_prompt = None

    def complete_json(
        self,
        system_prompt,
        payload,
    ):

        self.calls += 1

        self.last_payload = payload

        self.last_prompt = system_prompt

        return {
            "results": [

                {
                    "field_id": doc["field_id"],

                    "semantic": {
                        "semantic_type": "unknown",

                        "uncertainty": "high",

                        "reason":
                            "Mock abstention",
                    },

                    "ontology": {
                        "concept_id": None,

                        "uncertainty": "high",

                        "reason":
                            "Mock abstention",
                    },
                }

                for doc in payload["fields"]
            ]
        }


@pytest.fixture
def snapshot():

    path = (
        Path(__file__).resolve().parents[1]

        / "examples"

        / "medical-ontology.json"
    )

    return OntologySnapshot.model_validate_json(
        path.read_bytes()
    )


def test_dataset_size():
    """确保开发评测集规模固定。"""

    tables = build_context_tables()

    assert len(tables) == 8

    assert sum(
        len(table.targets)

        for table in tables
    ) == 16

    assert all(
        len(table.rows) == 40

        for table in tables
    )


def test_context_document():
    """验证表结构和邻域能够进入文档。"""

    table = build_context_tables()[0]

    _, documents, _ = prepare_table(table)

    target = documents[0]

    assert target.field_name == "ID"

    assert (
        target.table.table_name
        == "patient_master"
    )

    assert "NAME" in (
        target.table.nearby_fields
    )

    assert len(target.neighbors) > 0

    assert target.profile.available is True


def test_small_sample_suppression():
    """小样本不发送精确统计比例。"""

    profile = profile_fields(
        ["ID"],

        [["SECRET_SAMPLE_001"]],
    )

    documents = build_context_documents(
        profile,

        table_name="synthetic",
    )

    evidence = documents[0].profile

    assert evidence.available is False

    assert evidence.distinct_ratio is None

    assert evidence.null_ratio is None


def test_no_raw_sample_values():
    """验证原始数据值不会进入模型文档。"""

    profile = profile_fields(
        ["ID", "NAME"],

        [
            [
                "SECRET_PATIENT_123",
                "SECRET_PERSON_456",
            ]
        ],
    )

    documents = build_context_documents(
        profile,

        table_name="synthetic",
    )

    serialized = json.dumps(
        [
            doc.model_dump(mode="json")

            for doc in documents
        ],

        ensure_ascii=False,
    )

    assert "SECRET_PATIENT_123" not in serialized

    assert "SECRET_PERSON_456" not in serialized


def test_same_name_different_tables():
    """同名字段必须保留独立表上下文。"""

    tables = build_context_tables()

    _, first, _ = prepare_table(tables[0])

    _, second, _ = prepare_table(tables[1])

    assert first[0].field_name == "ID"

    assert second[0].field_name == "ID"

    assert (
        first[0].table.table_name
        != second[0].table.table_name
    )

    assert (
        first[0].table.nearby_fields
        != second[0].table.nearby_fields
    )


def test_ablation():
    """消融实验必须真正移除对应证据。"""

    table = build_context_tables()[0]

    _, documents, _ = prepare_table(table)

    full = documents[0]

    old = ablate(
        full,
        "v51_field_only",
    )

    prompt = ablate(
        full,
        "v52_prompt_only",
    )

    profile = ablate(
        full,
        "v52_profile",
    )

    structure = ablate(
        full,
        "v52_table",
    )

    assert "table" not in old.model_dump()

    assert prompt.profile.available is False

    assert prompt.table.table_name == ""

    assert prompt.neighbors == []

    assert profile.profile.available is True

    assert profile.table.table_name == ""

    assert structure.table.table_name != ""

    assert structure.neighbors == []

    # 原始文档不受消融操作影响。
    assert full.neighbors


def test_context_prompt(snapshot):
    """上下文 Prompt 和数据必须实际进入 Provider。"""

    table = build_context_tables()[0]

    _, documents, _ = prepare_table(table)

    provider = MockProvider()

    reasoner = ContextSemanticReasoner(
        provider,

        snapshot,
    )

    results = reasoner.reason(
        documents[:1]
    )

    assert provider.calls == 1

    assert "上下文感知" in provider.last_prompt

    assert "table" in (
        provider.last_payload["fields"][0]
    )

    assert "neighbors" in (
        provider.last_payload["fields"][0]
    )

    assert results["f0"].ontology.concept_id is None


def test_input_budget():
    """超出输入预算时不得调用模型。"""

    provider = MockProvider()

    wrapper = ContextProvider(
        provider,

        max_input_bytes=4096,
    )

    with pytest.raises(
        ValueError,

        match="budget exceeded",
    ):

        wrapper.complete_json(
            "test",

            {
                "fields": [
                    {"name": "x" * 10000}
                ]
            },
        )

    assert provider.calls == 0


def test_neighborhood_limit():
    """上下文必须保持有界。"""

    names = [
        f"field_{i}"

        for i in range(100)
    ]

    profile = profile_fields(
        names,

        [["test"] * 100],
    )

    documents = build_context_documents(
        profile,

        table_name="wide_table",

        neighbor_limit=2,

        window_size=3,
    )

    assert len(documents) == 100

    assert all(
        len(doc.neighbors) <= 2

        for doc in documents
    )

    assert all(
        len(doc.table.nearby_fields) <= 6

        for doc in documents
    )


def test_mock_end_to_end(snapshot):
    """
    完整验证：
    画像 -> FCG -> 语义文档 ->
    模型协议 -> SIR -> 评测指标。
    """

    tables = build_context_tables()

    prepared = [
        (
            table,
            *prepare_table(table),
        )

        for table in tables
    ]

    result = evaluate_variant(
        MockProvider(),

        snapshot,

        prepared,

        "v52_full",

        batch_size=8,
    )

    assert (
        result["metrics"]["total_fields"]
        == 16
    )

    assert (
        result["metrics"]["fp"]
        == 0
    )

    assert len(result["cases"]) == 16
