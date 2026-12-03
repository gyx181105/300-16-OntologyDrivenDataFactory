import pyarrow as pa
from odge.timeline.engine import configuration, entities, timeline


def _result(names_roles, reviews=None):
    fields = [{"field_id": f"f{i}", "name": n} for i, (n, *_rest) in enumerate(names_roles)]
    mappings = []
    for i, row in enumerate(names_roles):
        n, role, phase, ref = row[0], row[1], row[2], row[3]
        mappings.append({
            "field_id": f"f{i}",
            "business_name": n,
            "temporal_role": role,
            "phase": phase,
            "time_ref": ref,
            "concept_id": None,
        })
    return {
        "fields": fields,
        "draft": {"mappings": mappings},
        "reviews": reviews or {f"f{i}": "confirmed" for i in range(len(names_roles))},
    }


def test_reference_is_not_observation_date():
    table = pa.table({"id": ["p"], "surgery": ["2026-01-01"], "afp": [12]})
    fields = [
        {
            "field_id": f"f{i}", "ordinal": i, "label": n, "role": r, "phase": p,
            "time_ref": ref, "concept_id": None, "review": "confirmed",
        }
        for i, (n, r, p, ref) in enumerate([
            ("id", "none", None, None),
            ("surgery", "anchor", None, None),
            ("afp", "timed", "postoperative", "f1"),
        ])
    ]
    assert entities(table, fields, "f0")["items"] == ["p"]
    result = timeline(table, fields, "f0", "p", "f1")
    assert result["records"][0]["relative_day"] == 0
    assert result["records"][1]["date"] is None
    assert result["records"][1]["anchor_date"] == "2026-01-01"
    assert result["summary"]["phase_count"] == 1


def test_configuration_allows_pending_temporal_fields():
    table = pa.table({"id": ["p1"], "surgery": ["2026-01-10"], "afp": [860], "sex": ["男"]})
    result = _result([
        ("id", "none", None, None),
        ("surgery", "anchor", None, None),
        ("afp", "timed", "baseline", "f1"),
        ("sex", "none", None, None),
    ], reviews={"f0": "confirmed", "f1": "pending", "f2": "pending", "f3": "confirmed"})
    config = configuration(table, result)
    roles = {f["field_id"]: f["role"] for f in config["fields"]}
    assert roles == {"f0": "none", "f1": "anchor", "f2": "timed", "f3": "none"}
    assert config["diagnostics"]["anchor_fields"] == 1
    assert config["diagnostics"]["timed_fields"] == 1
    assert config["diagnostics"]["confirmed_fields"] == 2


def test_phase_mode_without_calendar_dates():
    table = pa.table({
        "id": ["P0001"],
        "sex": ["男"],
        "age": [58],
        "afp_pre": [860],
        "alt_pre": [95],
        "afp_post": [180],
    })
    result = _result([
        ("id", "none", None, None),
        ("sex", "none", None, None),
        ("age", "none", None, None),
        ("afp_pre", "timed", "preoperative", None),
        ("alt_pre", "timed", "preoperative", None),
        ("afp_post", "timed", "postoperative", None),
    ])
    config = configuration(table, result)
    out = timeline(table, config["fields"], "f0", "P0001")
    assert out["summary"]["dated_count"] == 0
    assert out["summary"]["phases"] == ["preoperative", "postoperative"]
    assert {a["label"] for a in out["attributes"]} >= {"sex", "age"}
    assert all(r["quality"] == "phase" for r in out["records"])
    assert "阶段" in (out["diagnostics"]["hint"] or "")


def test_datetime_strings_keep_calendar_day():
    from app.services.temporal import normalize_date
    assert normalize_date("2026-01-10 08:30:00") == "2026-01-10"
    assert normalize_date("2026/01/10T08:30:00") == "2026-01-10"
    assert normalize_date("2026-01-10T08:30:00.123Z") == "2026-01-10"
    assert normalize_date("6/22/1965 0:00") == "1965-06-22"
    assert normalize_date("12/1/2024 18:00") == "2024-12-01"
    assert normalize_date("11/18/1952 0:00") == "1952-11-18"


def test_timed_observation_gets_relative_day_from_time_ref():
    table = pa.table({
        "id": ["P0001"],
        "dx": ["2024-01-10"],
        "op": ["2024-02-09"],
        "afp_pre": [860],
        "afp_op": [720],
    })
    fields = [
        {"field_id": "f0", "ordinal": 0, "label": "患者标识", "role": "none", "phase": None, "time_ref": None, "concept_id": None, "review": "confirmed"},
        {"field_id": "f1", "ordinal": 1, "label": "确诊日期", "role": "anchor", "phase": "preoperative", "time_ref": None, "concept_id": None, "review": "confirmed"},
        {"field_id": "f2", "ordinal": 2, "label": "手术日期", "role": "anchor", "phase": "treatment", "time_ref": None, "concept_id": None, "review": "confirmed"},
        {"field_id": "f3", "ordinal": 3, "label": "术前AFP", "role": "timed", "phase": "preoperative", "time_ref": "f1", "concept_id": None, "review": "confirmed"},
        {"field_id": "f4", "ordinal": 4, "label": "治疗期AFP", "role": "timed", "phase": "treatment", "time_ref": "f2", "concept_id": None, "review": "confirmed"},
    ]
    out = timeline(table, fields, "f0", "P0001", "f1")
    afp = [r for r in out["records"] if "AFP" in r["label"]]
    assert [r["relative_day"] for r in afp] == [0, 30]
    assert out["summary"]["span_days"] == 30


def test_timed_observation_gets_date_from_csv_label_hint_without_time_ref():
    """Wide panels: 术前AFP uses 确诊日期 from the same CSV row when time_ref is empty."""
    table = pa.table({
        "id": ["P0001"],
        "确诊日期": ["2024-01-10"],
        "手术日期": ["2024-02-09"],
        "术前AFP": [860],
        "治疗期AFP": [720],
    })
    fields = [
        {"field_id": "f0", "ordinal": 0, "label": "患者标识", "role": "none", "phase": None, "time_ref": None, "concept_id": None, "review": "confirmed"},
        {"field_id": "f1", "ordinal": 1, "label": "确诊日期", "role": "anchor", "phase": "preoperative", "time_ref": None, "concept_id": None, "review": "confirmed"},
        {"field_id": "f2", "ordinal": 2, "label": "手术日期", "role": "anchor", "phase": "treatment", "time_ref": None, "concept_id": None, "review": "confirmed"},
        {"field_id": "f3", "ordinal": 3, "label": "术前AFP", "role": "timed", "phase": "preoperative", "time_ref": None, "concept_id": None, "review": "confirmed"},
        {"field_id": "f4", "ordinal": 4, "label": "治疗期AFP", "role": "timed", "phase": "treatment", "time_ref": None, "concept_id": None, "review": "confirmed"},
    ]
    out = timeline(table, fields, "f0", "P0001", "f1")
    afp = [r for r in out["records"] if "AFP" in r["label"]]
    assert [r["anchor_date"] for r in afp] == ["2024-01-10", "2024-02-09"]
    assert [r["relative_day"] for r in afp] == [0, 30]
