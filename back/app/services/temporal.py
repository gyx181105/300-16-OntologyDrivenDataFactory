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


def validate_mapping(fields: list[dict[str, Any]], mappings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate explicitly reviewed mappings; never trust client evidence."""
    ids = {str(f["field_id"]) for f in fields}
    if len(mappings) != len(ids) or {m.get("field_id") for m in mappings} != ids:
        raise ValueError("Mapping must cover every field exactly once")
    kinds = {m["field_id"]: m.get("kind") for m in mappings}
    result = []
    for m in mappings:
        kind = m.get("kind")
        phase = m.get("phase")
        ref = m.get("time_ref")
        if kind not in {"time", "observation", "intervention", "outcome", "static", "unknown"}:
            raise ValueError("Invalid temporal kind")
        if phase is not None and phase not in set(_PHASES.values()):
            raise ValueError("Invalid phase")
        if ref is not None and (kind not in {"observation", "intervention", "outcome"} or kinds.get(ref) != "time" or ref == m["field_id"]):
            raise ValueError("Invalid time reference")
        result.append({"field_id": m["field_id"], "kind": kind, "phase": phase,
                       "time_ref": ref, "status": "reviewed"})
    return result
