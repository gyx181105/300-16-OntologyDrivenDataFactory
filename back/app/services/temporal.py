"""Temporal field candidates. Never infer an observation date from a row order."""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

_DATE = re.compile(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}$")
_PHASES = {"术前": "preoperative", "术后": "postoperative", "基线": "baseline",
           "随访": "followup", "preoperative": "preoperative",
           "postoperative": "postoperative", "baseline": "baseline",
           "followup": "followup"}


def normalize_date(value: Any) -> str | None:
    """Accept explicit calendar dates only; do not invent precision."""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if not isinstance(value, str) or not _DATE.fullmatch(value.strip()):
        return None
    try:
        return datetime.strptime(value.strip().replace("/", "-"), "%Y-%m-%d").date().isoformat()
    except ValueError:
        return None


def profile_temporal_fields(fields: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return unapproved candidates keyed by stable field IDs.

    Examples are evidence, not a substitute for full-column validation.
    Ambiguous references remain unset for human review.
    """
    ids = [str(f["field_id"]) for f in fields]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate field IDs")
    result = []
    for field, field_id in zip(fields, ids):
        name = str(field.get("name", ""))
        physical = str(field.get("physical_type", "")).lower()
        examples = [v for v in (field.get("examples") or []) if v is not None and v != ""]
        valid = sum(normalize_date(v) is not None for v in examples)
        phase = next((p for token, p in _PHASES.items() if token in name.lower()), None)
        date_type = physical.startswith(("date", "timestamp", "datetime"))
        kind = "time" if date_type or (examples and valid == len(examples)) else "unknown"
        if kind == "unknown" and phase:
            kind = "observation"
        result.append({
            "field_id": field_id, "kind": kind, "phase": phase,
            "time_ref": None, "anchor_ref": None, "status": "proposed",
            "evidence": {"physical_type": physical, "sample_count": len(examples),
                         "parseable_dates": valid},
        })
    return result
