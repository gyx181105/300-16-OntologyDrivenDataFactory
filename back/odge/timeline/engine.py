"""Read-only timeline projection. Never invent event dates or states."""
from __future__ import annotations

import math
from collections import Counter
from datetime import date

import pyarrow as pa

from app.services.temporal import normalize_date

_PHASE_ORDER = ("baseline", "preoperative", "treatment", "postoperative", "followup")


def configuration(table, result):
    """Usable fields + diagnostics for why a timeline may be empty."""
    fields = result["fields"]
    mappings = {m["field_id"]: m for m in result["draft"]["mappings"]}
    reviews = result.get("reviews") or {}
    if len(fields) != table.num_columns:
        raise ValueError("Source schema mismatch")

    out = []
    role_counts = Counter()
    review_counts = Counter()
    for i, field in enumerate(fields):
        fid = field["field_id"]
        if fid != f"f{i}" or field["name"] != table.column_names[i]:
            raise ValueError("Source schema mismatch")
        m = mappings.get(fid, {})
        role = m.get("temporal_role") or "none"
        review = reviews.get(fid) or "pending"
        review_counts[review] += 1
        role_counts[role] += 1
        # Entity ID / static attrs: confirmed only.
        # Temporal projection: allow anchor/timed even if still pending after hydrate.
        usable = review == "confirmed" or role in {"anchor", "timed"}
        if not usable:
            continue
        out.append({
            "field_id": fid,
            "ordinal": i,
            "name": field["name"],
            "label": m.get("business_name") or field["name"],
            "role": role,
            "phase": m.get("phase"),
            "time_ref": m.get("time_ref"),
            "concept_id": m.get("concept_id"),
            "review": review,
        })

    return {
        "fields": out,
        "diagnostics": {
            "total_fields": len(fields),
            "usable_fields": len(out),
            "confirmed_fields": review_counts.get("confirmed", 0),
            "pending_fields": review_counts.get("pending", 0),
            "rejected_fields": review_counts.get("rejected", 0),
            "anchor_fields": role_counts.get("anchor", 0),
            "timed_fields": role_counts.get("timed", 0),
            "none_fields": role_counts.get("none", 0),
            "hint": _config_hint(review_counts, role_counts, out),
        },
    }


def _config_hint(review_counts, role_counts, usable):
    if not usable:
        return "没有可用字段：请先在语义工作台确认字段，或为日期/观测字段标注时间角色。"
    if role_counts.get("anchor", 0) == 0 and role_counts.get("timed", 0) == 0:
        return "尚无时间锚点或相对时间字段：可在「时间本体」中标注，或重新生成/回填时间语义。"
    if review_counts.get("confirmed", 0) == 0:
        return "时间字段已识别但尚未确认：仍可预览；建议在语义工作台确认后保存。"
    return "已加载可用字段。选择实体 ID 与时间基准后查看历史。"


def _field(fields, fid):
    for f in fields:
        if f["field_id"] == fid:
            return f
    raise ValueError("Select a usable field")


def _key(value):
    if value is None or not str(value).strip():
        return None
    return str(value)


def _present(value) -> bool:
    if value is None:
        return False
    if isinstance(value, float) and not math.isfinite(value):
        return False
    return bool(str(value).strip())


def _scalar(value):
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


# Wide CSV panels (ADR-004): lab column prefix → date column label substring (same row).
# Import stays wide; dates are resolved here from CSV columns, never invented.
_LABEL_DATE_HINTS = (
    ("稳定期", "稳定期日期"),
    ("随访", "随访日期"),
    ("术后", "复查日期"),
    ("治疗期", "手术日期"),
    ("术前", "确诊日期"),
    ("基线", "确诊日期"),
)


def _row_ref_date(field, fields, cols, row_index, by_id):
    """Resolve observation date from CSV: explicit time_ref, same-phase anchor, or label hint."""
    ref = by_id.get(field.get("time_ref"))
    if ref and ref["role"] == "anchor":
        got = normalize_date(cols[ref["field_id"]][row_index])
        if got:
            return got
    phase = field.get("phase")
    if phase:
        for anchor in fields:
            if anchor["role"] != "anchor" or anchor.get("phase") != phase:
                continue
            got = normalize_date(cols[anchor["field_id"]][row_index])
            if got:
                return got
    label = field.get("label") or field.get("name") or ""
    for prefix, date_label in _LABEL_DATE_HINTS:
        if not (label.startswith(prefix) or prefix in label):
            continue
        for anchor in fields:
            if anchor["role"] != "anchor":
                continue
            text = f"{anchor.get('label') or ''} {anchor.get('name') or ''}"
            if date_label not in text:
                continue
            got = normalize_date(cols[anchor["field_id"]][row_index])
            if got:
                return got
    return None


def entities(table, fields, entity_field, search="", offset=0, limit=100):
    f = _field(fields, entity_field)
    keys = sorted({
        k for v in table.column(f["ordinal"]).to_pylist()
        if (k := _key(v)) is not None and search.casefold() in k.casefold()
    })
    return {"items": keys[offset:offset + limit], "total": len(keys)}


def timeline(table, fields, entity_field, entity_id, anchor_field=None, state_fields=()):
    entity = _field(fields, entity_field)
    anchor = _field(fields, anchor_field) if anchor_field else None
    if anchor and anchor["role"] != "anchor":
        raise ValueError("Invalid anchor")
    states = set(state_fields or ())
    for fid in states:
        if _field(fields, fid)["role"] != "timed":
            raise ValueError("State field must be timed")

    indices = [
        i for i, v in enumerate(table.column(entity["ordinal"]).to_pylist())
        if _key(v) == entity_id
    ]
    if not indices:
        raise ValueError("Entity not found")
    if len(indices) * len(fields) > 100_000:
        raise ValueError("Entity timeline exceeds record budget")

    by_id = {f["field_id"]: f for f in fields}
    cols = {
        f["field_id"]: table.column(f["ordinal"]).take(pa.array(indices, type=pa.int64())).to_pylist()
        for f in fields
    }
    anchors = {normalize_date(v) for v in cols[anchor_field]} - {None} if anchor else set()
    origin = next(iter(anchors)) if len(anchors) == 1 else None

    attributes = []
    records = []
    nonempty_temporal = 0
    for j, source_row in enumerate(indices):
        for f in fields:
            fid = f["field_id"]
            if fid == entity_field:
                continue
            v = cols[fid][j]
            if not _present(v):
                continue
            role = f["role"]
            if role == "none":
                if f.get("review") == "confirmed" and not any(a["field_id"] == fid for a in attributes):
                    attributes.append({
                        "field_id": fid,
                        "label": f["label"],
                        "value": _scalar(v),
                        "source_row": source_row,
                    })
                continue
            if role not in {"anchor", "timed"}:
                continue
            nonempty_temporal += 1
            # Dates come from CSV columns only (time_ref / same-phase anchor / label hint).
            ref_date = (
                None
                if role != "timed"
                else _row_ref_date(f, fields, cols, j, by_id)
            )
            # Anchor fields use their own cell as the calendar date.
            actual = normalize_date(v) if role == "anchor" else None
            relative = None
            if actual and origin:
                relative = (date.fromisoformat(actual) - date.fromisoformat(origin)).days
            elif ref_date and origin:
                relative = (date.fromisoformat(ref_date) - date.fromisoformat(origin)).days
            kind = (
                "event" if role == "anchor"
                else ("state" if fid in states else "observation")
            )
            quality = (
                "date" if actual
                else ("anchor_ref" if ref_date else ("phase" if f.get("phase") else "unknown"))
            )
            records.append({
                "field_id": fid,
                "concept_id": f.get("concept_id"),
                "label": f["label"],
                "kind": kind,
                "value": _scalar(v),
                "date": actual,
                "anchor_date": ref_date,
                "relative_day": relative,
                "phase": f.get("phase"),
                "source_row": source_row,
                "quality": quality,
                "review": f.get("review"),
            })

    records.sort(key=lambda r: (
        r["date"] is None,
        r["date"] or "",
        _PHASE_ORDER.index(r["phase"]) if r["phase"] in _PHASE_ORDER else 99,
        r["source_row"],
        r["field_id"],
    ))

    dated = [r for r in records if r["date"]]
    span = None
    if len(dated) >= 2:
        days = sorted(date.fromisoformat(r["date"]) for r in dated)
        span = (days[-1] - days[0]).days

    phases = sorted(
        {r["phase"] for r in records if r["phase"]},
        key=lambda p: _PHASE_ORDER.index(p) if p in _PHASE_ORDER else 99,
    )

    return {
        "entity_id": entity_id,
        "origin": origin,
        "anchor_ambiguous": len(anchors) > 1,
        "attributes": attributes[:24],
        "records": records,
        "summary": {
            "attribute_count": len(attributes),
            "event_count": sum(1 for r in records if r["kind"] == "event"),
            "observation_count": sum(1 for r in records if r["kind"] == "observation"),
            "state_count": sum(1 for r in records if r["kind"] == "state"),
            "dated_count": len(dated),
            "phase_count": len(phases),
            "phases": phases,
            "span_days": span,
            "nonempty_temporal_values": nonempty_temporal,
        },
        "diagnostics": {
            "row_count": len(indices),
            "usable_fields": len(fields),
            "anchor_fields": sum(1 for f in fields if f["role"] == "anchor"),
            "timed_fields": sum(1 for f in fields if f["role"] == "timed"),
            "static_fields": sum(1 for f in fields if f["role"] == "none"),
            "hint": _entity_hint(records, attributes, nonempty_temporal, origin),
        },
    }


def _entity_hint(records, attributes, nonempty_temporal, origin):
    if records:
        if not any(r["date"] for r in records) and any(r["phase"] for r in records):
            return "无明确日历日期；可切换到「阶段」模式查看基线/术前/术后状态。"
        if origin is None and any(r["date"] for r in records):
            return "已有绝对日期；选择唯一时间基准后可显示相对日。"
        return "已构建实体历史；不虚构缺失日期。"
    if attributes:
        return "仅有静态/基线属性，尚无时间锚点或带值的时间观测；请检查时间角色与单元格是否为空。"
    if nonempty_temporal == 0:
        return "选中实体在时间相关字段上没有非空值。"
    return "未生成记录：请确认实体 ID、时间角色与数据内容。"
