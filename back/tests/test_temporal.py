from app.services.temporal import (
    enrich_fields_with_business_names,
    normalize_date,
    profile_temporal_fields,
)
import pytest


def test_explicit_dates_only():
    assert normalize_date("2024/2/29") == "2024-02-29"
    assert normalize_date("2023-02-29") is None
    assert normalize_date(20240101) is None
    assert normalize_date("2024") is None


def test_candidates_do_not_invent_references():
    fields = [
        {"field_id": "a", "name": "手术日期", "examples": ["2024-01-01"]},
        {"field_id": "b", "name": "术前AFP", "examples": [12]},
        {"field_id": "c", "name": "年龄", "examples": [50]},
    ]
    result = profile_temporal_fields(fields)
    assert [f["kind"] for f in result] == ["time", "observation", "unknown"]
    assert result[1]["phase"] == "preoperative"
    assert all(f["time_ref"] is None and f["status"] == "proposed" for f in result)


def test_name_and_business_name_propose_time_without_examples():
    fields = [
        {"field_id": "a", "name": "death_time", "physical_type": "string", "examples": []},
        {"field_id": "b", "name": "death_or_last_visit_date", "physical_type": "string"},
        {"field_id": "c", "name": "基线_birth_date", "physical_type": "string", "examples": ["x", "y"]},
        {"field_id": "d", "name": "col_x", "business_name": "死亡时间", "physical_type": "string"},
    ]
    result = profile_temporal_fields(fields)
    assert [f["kind"] for f in result] == ["time", "time", "time", "time"]
    assert result[2]["phase"] == "baseline"
    assert all(f["evidence"]["name_hint"] for f in result)


def test_enrich_fields_uses_draft_business_name():
    result = {
        "fields": [{"field_id": "a", "name": "col_x", "physical_type": "string"}],
        "draft": {"mappings": [{"field_id": "a", "business_name": "死亡或末次就诊日期"}]},
        "business_names": {},
    }
    enriched = enrich_fields_with_business_names(result)
    assert enriched[0]["business_name"] == "死亡或末次就诊日期"
    assert profile_temporal_fields(enriched)[0]["kind"] == "time"


def test_name_heuristics_skip_duration_and_count_fields():
    fields = [
        {"field_id": "a", "name": "times_of_inhospitalization", "examples": [1, 2]},
        {"field_id": "b", "name": "postoperative_inhospital_length", "examples": [7]},
        {"field_id": "c", "name": "基线_gender", "examples": ["男"]},
    ]
    result = profile_temporal_fields(fields)
    assert [f["kind"] for f in result] == ["unknown", "observation", "observation"]
    assert result[1]["phase"] == "postoperative"
    assert result[2]["phase"] == "baseline"


def test_duplicate_ids_rejected():
    with pytest.raises(ValueError):
        profile_temporal_fields([{"field_id":"a"}, {"field_id":"a"}])


def test_review_rejects_non_time_reference():
    from app.services.temporal import validate_mapping
    fields = [{"field_id":"a"}, {"field_id":"b"}]
    mappings = [{"field_id":"a","kind":"static"}, {"field_id":"b","kind":"observation","time_ref":"a"}]
    with pytest.raises(ValueError):
        validate_mapping(fields, mappings)
    mappings[0]["kind"] = "time"
    assert validate_mapping(fields, mappings)[1]["status"] == "reviewed"


def test_hydrate_fills_legacy_draft_without_temporal_roles():
    from app.services.temporal import hydrate_draft_temporal

    result = {
        "fields": [
            {"field_id": "a", "name": "基线_birth_date", "physical_type": "string", "examples": []},
            {"field_id": "b", "name": "术前AFP", "physical_type": "decimal", "examples": [1]},
            {"field_id": "c", "name": "patient_sn", "physical_type": "string", "examples": ["P1"]},
        ],
        "draft": {
            "concepts": [],
            "mappings": [
                {"field_id": "a", "concept_id": None, "description": "出生日期"},
                {"field_id": "b", "concept_id": None, "description": "术前指标"},
                {"field_id": "c", "concept_id": None, "description": "编号"},
            ],
        },
        "business_names": {"a": "基线出生日期"},
    }
    hydrated = hydrate_draft_temporal(result)
    roles = {m["field_id"]: m["temporal_role"] for m in hydrated["draft"]["mappings"]}
    assert roles == {"a": "anchor", "b": "timed", "c": "none"}
    assert hydrated["draft"]["mappings"][0]["phase"] == "baseline"
    assert hydrated["draft"]["mappings"][1]["phase"] == "preoperative"


def test_hydrate_keeps_existing_llm_temporal_roles():
    from app.services.temporal import hydrate_draft_temporal

    result = {
        "fields": [{"field_id": "a", "name": "birth_date", "examples": ["2020-01-01"]}],
        "draft": {
            "mappings": [
                {
                    "field_id": "a",
                    "concept_id": None,
                    "description": "x",
                    "temporal_role": "none",
                }
            ]
        },
    }
    # Explicit none with no other temporal roles → still hydrates from heuristics.
    hydrated = hydrate_draft_temporal(result)
    assert hydrated["draft"]["mappings"][0]["temporal_role"] == "anchor"

    result["draft"]["mappings"][0]["temporal_role"] = "anchor"
    kept = hydrate_draft_temporal(result)
    assert kept["draft"]["mappings"][0]["temporal_role"] == "anchor"
