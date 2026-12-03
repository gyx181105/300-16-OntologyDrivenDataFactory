from odge.course.ai_brief import _validate


def test_validate_drops_unknown_highlights_and_bad_phase_dates():
    events = [
        {"id": "e0", "kind": "visit", "date": "2018-01-23", "title": "住院"},
        {"id": "e1", "kind": "surgery", "date": "2018-01-25", "title": "手术"},
        {"id": "e2", "kind": "followup", "date": "2025-06-16", "title": "门诊"},
    ]
    out = _validate(
        {
            "summary": "  测试摘要  ",
            "milestones": ["入院", "手术"],
            "phases": [
                {"name": "围术期", "start": "2018-01-23", "end": "2018-01-25"},
                {"name": "假日期", "start": "2099-01-01", "end": "2099-01-02"},
            ],
            "highlight_ids": ["e1", "e99", "e2"],
            "notes": ["仅一条检验"],
            "observation_series": [
                {
                    "label": "AFP",
                    "source": "synthetic",
                    "points": [
                        {"date": "2018-01-23", "value": 100},
                        {"date": "2018-06-01", "value": 80},
                        {"date": "2020-01-01", "value": 40},
                        {"date": "2025-06-16", "value": 12},
                        {"date": "2099-01-01", "value": 1},
                    ],
                }
            ],
        },
        events,
    )
    assert out["summary"] == "测试摘要"
    assert out["highlight_ids"] == ["e1", "e2"]
    assert out["phases"] == [
        {"name": "围术期", "start": "2018-01-23", "end": "2018-01-25"}
    ]
    assert out["notes"] == ["仅一条检验"]
    assert len(out["observation_series"]) == 1
    dates = [p["date"] for p in out["observation_series"][0]["points"]]
    assert "2099-01-01" not in dates
    assert dates[0] == "2018-01-23"
    assert dates[-1] == "2025-06-16"


def test_validate_fills_default_highlights_from_kinds():
    events = [
        {"id": "e0", "kind": "lab", "date": "2018-01-24", "title": "IMA"},
        {"id": "e1", "kind": "surgery", "date": "2018-01-25", "title": "切除"},
        {"id": "e2", "kind": "visit", "date": "2018-01-23", "title": "住院"},
    ]
    out = _validate({"summary": "ok", "highlight_ids": []}, events)
    assert "e1" in out["highlight_ids"]
    assert "e2" in out["highlight_ids"]
    # fallback synthetic series when model omits it
    assert out["observation_series"]
    assert out["observation_series"][0]["source"] == "synthetic"
    assert len(out["observation_series"][0]["points"]) >= 3
