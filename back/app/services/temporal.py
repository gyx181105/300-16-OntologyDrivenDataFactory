"""Temporal field candidates. Never infer an observation date from a row order."""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

_DATE = re.compile(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}$")
# Longer / more specific tokens first so「治疗前」不会先命中「治疗」。
_PHASES = {
    "治疗前": "preoperative",
    "术前": "preoperative",
    "确诊": "preoperative",
    "术后": "postoperative",
    "复查": "postoperative",
    "稳定期": "followup",
    "稳定": "followup",
    "基线": "baseline",
    "随访": "followup",
    "治疗期": "treatment",
    "治疗": "treatment",
    "手术": "treatment",
    "preoperative": "preoperative",
    "postoperative": "postoperative",
    "baseline": "baseline",
    "followup": "followup",
    "treatment": "treatment",
    "stable": "followup",
}
# 对齐 table_ontology_promote 的日期词，并覆盖 *_date / *_time；不做 USTS。
_TIME_NAME = re.compile(
    r"(日期|时间|出生|生日|birth)|(?:^|_)(date|time|datetime)(?:$|_)",
    re.IGNORECASE,
)
_NOT_TIME_NAME = re.compile(
    r"(times_of|duration|interval|inhospital_length|_length$|^age$|_age$|住院天数|时长)",
    re.IGNORECASE,
)


_DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%Y-%m-%d %H:%M:%S",
    "%Y/%m/%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y/%m/%d %H:%M",
    # US / Excel exports common in clinical CSV dumps
    "%m/%d/%Y",
    "%m/%d/%Y %H:%M",
    "%m/%d/%Y %H:%M:%S",
)


def normalize_date(value: Any) -> str | None:
    """Accept explicit calendar dates only; do not invent precision."""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    if _DATE.fullmatch(text):
        try:
            return datetime.strptime(text.replace("/", "-"), "%Y-%m-%d").date().isoformat()
        except ValueError:
            return None
    # Datetime strings → calendar day only; strip timezone / fractional seconds.
    candidate = text.replace("Z", "").split("+", 1)[0].strip()
    if "." in candidate and ("T" in candidate or " " in candidate):
        candidate = candidate.split(".", 1)[0]
    # Prefer original slash forms first so US m/d/Y is not mangled into Y-m-d attempts.
    variants = (candidate, candidate.replace("/", "-"))
    for raw in variants:
        for fmt in _DATE_FORMATS:
            try:
                return datetime.strptime(raw, fmt).date().isoformat()
            except ValueError:
                continue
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
        low = f"{name} {label}".lower()
        if phase is None and re.search(r"last_visit|death_or_last|随访|末次就诊", low):
            phase = "followup"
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
    linked = _link_time_refs(result.get("fields") or [], next_mappings)
    if linked is not next_mappings:
        changed = True
        next_mappings = linked
    if not changed:
        return result
    return {**result, "draft": {**draft, "mappings": next_mappings}}


def _link_time_refs(
    fields: list[dict[str, Any]], mappings: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Attach timed fields to a same-phase / name-matched date anchor when unset."""
    names = {
        str(f.get("field_id")): str(f.get("name") or f.get("business_name") or "")
        for f in fields
        if isinstance(f, dict) and f.get("field_id")
    }
    anchors = [
        m for m in mappings
        if isinstance(m, dict) and m.get("temporal_role") == "anchor"
    ]
    if not anchors:
        return mappings

    def pick(*needles: str) -> str | None:
        for m in anchors:
            label = names.get(str(m["field_id"]), "").lower()
            if any(n in label for n in needles):
                return str(m["field_id"])
        return None

    by_phase: dict[str, str] = {}
    for m in anchors:
        phase = m.get("phase")
        fid = str(m["field_id"])
        if phase and phase not in by_phase:
            by_phase[str(phase)] = fid

    fallback = {
        "preoperative": pick("确诊日期", "治疗前", "术前日期", "diagnosis"),
        "treatment": pick("手术日期", "surgery", "治疗期日期"),
        "postoperative": pick("复查日期", "术后复查", "postoperative", "术后日期"),
        "followup": pick("稳定期复查", "随访日期", "followup", "stable"),
        "baseline": pick("基线", "birth_date", "出生"),
    }
    out: list[dict[str, Any]] = []
    changed = False
    for m in mappings:
        if not isinstance(m, dict) or m.get("temporal_role") != "timed":
            out.append(m)
            continue
        if m.get("time_ref"):
            out.append(m)
            continue
        phase = m.get("phase")
        ref = (by_phase.get(str(phase)) if phase else None) or (
            fallback.get(str(phase)) if phase else None
        )
        label = names.get(str(m["field_id"]), "").lower()
        if not ref:
            if "surgery" in label or "treatment" in label:
                ref = fallback["treatment"]
            elif "preoperative" in label or "术前" in label:
                ref = fallback["preoperative"]
            elif "postoperative" in label or "术后" in label:
                ref = fallback["postoperative"]
            elif "followup" in label or "stable" in label or "随访" in label:
                ref = fallback["followup"]
        if ref and ref != m.get("field_id"):
            changed = True
            out.append({**m, "time_ref": ref})
        else:
            out.append(m)
    return out if changed else mappings
