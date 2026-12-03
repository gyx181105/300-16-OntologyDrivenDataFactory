from app.services.temporal import normalize_date, profile_temporal_fields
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
