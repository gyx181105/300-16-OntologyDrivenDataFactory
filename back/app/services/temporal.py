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
# 对齐 table_ontology_promote 的日期词，并覆盖 *_date / *_time；不做 USTS。
_TIME_NAME = re.compile(
    r"(日期|时间|出生|生日|birth)|(?:^|_)(date|time|datetime)(?:$|_)",
    re.IGNORECASE,
)
_NOT_TIME_NAME = re.compile(
    r"(times_of|duration|interval|inhospital_length|_length$|^age$|_age$|住院天数|时长)",
    re.IGNORECASE,
)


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


def _label(field: dict[str, Any]) -> str:
    name = str(field.get("name", "")).strip()
    business = str(field.get("business_name") or "").strip()
    return f"{name} {business}".strip()


def _name_hints_time(label: str) -> bool:
    if not label or _NOT_TIME_NAME.search(label):
        return False
    return bool(_TIME_NAME.search(label))


def enrich_fields_with_business_names(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Attach draft business_name onto source fields for temporal profiling."""
    fields = list(result.get("fields") or [])
    overrides = result.get("business_names") or {}
    mappings = {
        m["field_id"]: m
        for m in ((result.get("draft") or {}).get("mappings") or [])
        if isinstance(m, dict) and m.get("field_id")
    }
    enriched: list[dict[str, Any]] = []
    for field in fields:
        fid = field["field_id"]
        business = (
            overrides.get(fid)
            or (mappings.get(fid) or {}).get("business_name")
            or field.get("business_name")
            or ""
        )
        business = str(business).strip()
        enriched.append({**field, "business_name": business} if business else dict(field))
    return enriched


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
        label = _label(field)
        name = str(field.get("name", ""))
        physical = str(field.get("physical_type", "")).lower()
        examples = [v for v in (field.get("examples") or []) if v is not None and v != ""]
        valid = sum(normalize_date(v) is not None for v in examples)
        phase = next((p for token, p in _PHASES.items() if token in name.lower() or token in label.lower()), None)
        date_type = physical.startswith(("date", "timestamp", "datetime"))
        name_hint = _name_hints_time(label)
        kind = "time" if date_type or (examples and valid == len(examples)) or name_hint else "unknown"
        if kind == "unknown" and phase:
            kind = "observation"
        result.append({
            "field_id": field_id, "kind": kind, "phase": phase,
            "time_ref": None, "anchor_ref": None, "status": "proposed",
            "evidence": {
                "physical_type": physical,
                "sample_count": len(examples),
                "parseable_dates": valid,
                "name_hint": name_hint,
            },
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


_KIND_TO_ROLE = {
    "time": "anchor",
    "observation": "timed",
    "intervention": "timed",
    "outcome": "timed",
    "static": "none",
    "unknown": "none",
}


def hydrate_draft_temporal(result: dict[str, Any]) -> dict[str, Any]:
    """Fill temporal_role on legacy drafts that predate the unified schema.

    Only runs when no mapping is already marked anchor/timed, so LLM-reviewed
    temporal annotations are not overwritten. Prefers saved temporal_review,
    otherwise the same name/type heuristics as the old temporal panel.
    """
    draft = result.get("draft")
    if not isinstance(draft, dict):
        return result
    mappings = draft.get("mappings")
    if not isinstance(mappings, list) or not mappings:
        return result
    if any(
        isinstance(m, dict) and m.get("temporal_role") in {"anchor", "timed"}
        for m in mappings
    ):
        return result

    by_id: dict[str, dict[str, Any]] = {}
    review = result.get("temporal_review")
    if isinstance(review, list) and review:
        by_id = {
            str(m["field_id"]): m
            for m in review
            if isinstance(m, dict) and m.get("field_id")
        }
    if not by_id:
        try:
            fields = enrich_fields_with_business_names(result)
            by_id = {c["field_id"]: c for c in profile_temporal_fields(fields)}
        except (KeyError, TypeError, ValueError):
            return result

    next_mappings: list[dict[str, Any]] = []
    changed = False
    for mapping in mappings:
        if not isinstance(mapping, dict) or not mapping.get("field_id"):
            next_mappings.append(mapping)
            continue
        src = by_id.get(str(mapping["field_id"]))
        if not src:
            next_mappings.append(mapping)
            continue
        role = _KIND_TO_ROLE.get(str(src.get("kind") or "unknown"), "none")
        phase = src.get("phase") if role in {"anchor", "timed"} else None
        time_ref = src.get("time_ref") if role == "timed" else None
        if (
            mapping.get("temporal_role") == role
            and mapping.get("phase") == phase
            and mapping.get("time_ref") == time_ref
        ):
            next_mappings.append(mapping)
            continue
        changed = True
        next_mappings.append({
            **mapping,
            "temporal_role": role,
            "phase": phase,
            "time_ref": time_ref,
        })
    if not changed:
        return result
    return {**result, "draft": {**draft, "mappings": next_mappings}}
