"""字段级抽样：去重、截断、标识脱敏，并保留少量关联行。"""
import pyarrow as pa

from odge.ontology.table_context import build_context, compact_payload, sample_field_examples


def test_boolean_and_enum_examples_dedup():
    values = ["男", None, "女", "男", "", "未知", "女"]
    examples = sample_field_examples(values, name="gender", physical_type="string")
    assert examples == ("男", "女", "未知")


def test_numeric_representative_examples():
    values = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, None]
    examples = sample_field_examples(values, name="score", physical_type="integer")
    assert examples[0] == 1
    assert examples[-1] == 10
    assert 5 in examples or 6 in examples


def test_long_text_truncated():
    text = "患者因肝占位入院，" + ("病史描述" * 40)
    other = "既往乙肝病史十年，" + ("随访记录" * 40)
    examples = sample_field_examples([text, other, None], name="present_illness", physical_type="string")
    assert len(examples) == 1
    assert len(str(examples[0])) == 128


def test_identifier_masked():
    examples = sample_field_examples(
        ["A123456789", "A123456789", "B987654321"],
        name="patient_id",
        physical_type="string",
    )
    assert examples == ("A***9", "B***1")


def test_build_context_field_centric_payload():
    table = pa.table({
        "gender": ["男", "女", "男", None, "女"],
        "afp": [12.5, 320.8, 12.5, None, 1200.0],
        "patient_id": ["P001", "P002", "P001", "P003", "P002"],
    })
    context = build_context("ds1", table, sample_limit=2)
    assert len(context.fields) == 3
    assert context.fields[0].examples == ("男", "女")
    assert context.fields[1].examples  # numeric representatives
    assert all("***" in str(item) for item in context.fields[2].examples)
    assert 1 <= len(context.sample_rows) <= 2

    import json
    payload = json.loads(compact_payload(context, "demo"))
    assert "relation_samples" in payload
    assert payload["fields"][0]["examples"] == ["男", "女"]
    assert "samples" not in payload
