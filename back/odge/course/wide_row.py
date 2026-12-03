"""Wide-row course projection for baseline-style CSV snapshots.

One patient row → dated events + discrete state bands. Dates come only from
CSV cells (never invented). Independent of ontology timeline engine.

Supports Chinese labels and English physical names from baseline multi-header CSV.
"""
from __future__ import annotations

from datetime import date

import pyarrow as pa

from app.services.temporal import normalize_date

# (kind, date column needles, title cols, detail cols) — zh + en
_EVENT_SPECS: tuple[tuple[str, tuple[str, ...], tuple[str, ...], tuple[str, ...]], ...] = (
    (
        "visit",
        ("就诊/入院日期", "入院时间", "visit_date", "admission_time"),
        ("就诊类型", "主诊断", "visit_type", "main_diagnosis"),
        ("主诊断ICD10名称", "西医门急诊诊断", "icd10_name", "out_diagnosis_name"),
    ),
    (
        "diagnosis",
        ("诊断日期", "diagnosis_date"),
        ("诊断名称", "诊断类型", "disease_name", "diagnosis_type_name"),
        ("诊断ICD10名称", "icd10_name"),
    ),
    (
        "order",
        ("开立时间", "prescribed_time"),
        ("检验套餐名称", "item_chinese_name"),
        (),
    ),
    (
        "lab",
        ("检验日期", "test_time"),
        ("检验项目名称(归一)", "检验项目名称", "item_name"),
        ("检验定量结果", "检验定量结果单位", "检验异常标示", "test_result", "unit", "abnormal_indicator"),
    ),
    (
        "exam",
        ("检查日期", "exam_date"),
        ("检查名称(归一)", "检查名称", "exam_name"),
        ("检查结论", "检查类型", "检查部位", "exam_conclusion", "exam_type", "exam_site"),
    ),
    (
        "surgery",
        ("手术开始时间", "surgery_start_datetime"),
        ("手术名称", "surgical_name"),
        (
            "术后诊断",
            "术前诊断",
            "手术结束时间",
            "post_operative_diagnosis",
            "pre_operative_diagnosis",
            "surgery_end_datetime",
        ),
    ),
    (
        "followup",
        ("死亡或末次就诊随访时间", "death_or_last_visit_date"),
        ("末次就诊类型", "last_visit_type"),
        (
            "末次(门诊/出院)诊断",
            "末次就诊现病史",
            "last_diagnosis",
            "last_visit_history_of_present_illness",
        ),
    ),
    (
        "death",
        ("死亡时间", "death_time"),
        ("死亡原因", "death_reason"),
        (),
    ),
)

_NA = {"", "na", "n/a", "null", "none", "nan", "-", "—"}

# Date-column false positives (duration / count fields).
_SKIP_DATE_COLS = (
    "times_of",
    "时长",
    "length",
    "_age",
    "surgery_time_length",
    "surgery_blood_loss",
)


def _present(value) -> bool:
    if value is None:
        return False
    text = str(value).strip()
    return bool(text) and text.casefold() not in _NA


def _cell(row: dict[str, str], *names: str) -> str:
    for name in names:
        if name in row and _present(row[name]):
            return str(row[name]).strip()
    for name in names:
        for key, val in row.items():
            if name in key and _present(val):
                return str(val).strip()
    return ""


def _is_cjk(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in text)


def _match_columns(column_names: list[str], needles: tuple[str, ...]) -> list[str]:
    """Match exact names, deduped suffixes (exam_date_2), or CJK substring labels.

    Avoid English substring traps like visit_date ⊂ death_or_last_visit_date.
    """
    hits: list[str] = []
    for col in column_names:
        low = col.casefold()
        if any(s in low for s in _SKIP_DATE_COLS):
            continue
        for needle in needles:
            if col == needle or col.startswith(needle + "_"):
                hits.append(col)
                break
            if _is_cjk(needle) and needle in col:
                hits.append(col)
                break
    return hits


def prefer_entity_column(column_names: list[str]) -> str | None:
    ranked: list[tuple[int, str]] = []
    for name in column_names:
        low = name.casefold()
        score = 0
        if name in {"patient_sn", "患者标识"} or "patient_sn" in low:
            score += 30
        if "患者" in name and ("标识" in name or "id" in low):
            score += 20
        if low.endswith("_sn") or low in {"patient_id", "person_id"}:
            score += 12
        if score:
            ranked.append((score, name))
    ranked.sort(key=lambda x: (-x[0], x[1]))
    return ranked[0][1] if ranked else (column_names[0] if column_names else None)


def list_entities(table: pa.Table, entity_column: str, search: str = "", offset: int = 0, limit: int = 100):
    if entity_column not in table.column_names:
        raise ValueError("Unknown entity column")
    keys = sorted({
        str(v).strip()
        for v in table.column(entity_column).to_pylist()
        if _present(v) and search.casefold() in str(v).casefold()
    })
    return {"items": keys[offset:offset + limit], "total": len(keys), "entity_column": entity_column}


def _row_dict(table: pa.Table, index: int) -> dict[str, str]:
    out: dict[str, str] = {}
    for name in table.column_names:
        val = table.column(name)[index].as_py()
        out[name] = "" if val is None else str(val)
    return out


def _build_events(row: dict[str, str], source_row: int) -> list[dict]:
    events: list[dict] = []
    used_dates: set[tuple] = set()

    for kind, date_needles, title_cols, detail_cols in _EVENT_SPECS:
        date_cols = _match_columns(list(row.keys()), date_needles)

        for slot, date_col in enumerate(date_cols):
            raw = row.get(date_col, "")
            if not _present(raw):
                continue
            day = normalize_date(raw)
            if not day:
                continue

            if kind == "exam" and slot >= 1:
                # Second exam_date* pairs with exam_name_2 / pathology fields.
                title = _cell(
                    row,
                    "exam_name_2",
                    "检查名称",
                    "imaging_conclusion",
                    "病理结论",
                ) or kind
                details = [
                    p
                    for p in (
                        _cell(row, "imaging_conclusion", "病理结论"),
                        _cell(row, "imaging_finding", "病理所见"),
                    )
                    if p
                ]
            else:
                title = _cell(row, *title_cols) or kind
                details = [p for col in detail_cols if (p := _cell(row, col))]

            if kind == "lab":
                value = _cell(row, "检验定量结果", "检验定性定量结果", "test_result", "hybrid_result")
                unit = _cell(row, "检验定量结果单位", "unit")
                item = _cell(row, "检验项目名称(归一)", "检验项目名称", "item_name")
                if value:
                    title = f"{item or '检验'} = {value}" + (f" {unit}" if unit else "")

            if kind == "visit" and date_col in {"admission_time", "入院时间"}:
                # Prefer visit_date when both present same day — keep admission as visit too
                # but collapse identical title/date.
                pass

            label_key = (kind, day, title[:80])
            if label_key in used_dates:
                continue
            used_dates.add(label_key)

            event_kind = kind
            if kind == "exam" and any(tok in title for tok in ("活检", "病理", "patholog", "biopsy")):
                event_kind = "pathology"

            events.append({
                "kind": event_kind,
                "date": day,
                "datetime_raw": str(raw).strip(),
                "title": title[:160],
                "detail": " · ".join(details)[:400],
                "date_column": date_col,
                "source_row": source_row,
            })

    events.sort(key=lambda e: (e["date"], e["kind"], e["title"]))
    return events


def _build_states(events: list[dict], row: dict[str, str]) -> list[dict]:
    by_kind = {e["kind"]: e["date"] for e in events}
    death = by_kind.get("death")
    visit = by_kind.get("visit") or by_kind.get("diagnosis")
    surgery = by_kind.get("surgery")
    followup = by_kind.get("followup")

    milestones: list[tuple[str, str, str]] = []
    if visit:
        milestones.append((visit, "admitted", "入院/就诊"))
    if surgery:
        milestones.append((surgery, "operated", "已手术"))
    if followup and followup != death:
        milestones.append((followup, "followup", "随访"))
    if death:
        milestones.append((death, "deceased", "死亡"))

    milestones.sort(key=lambda m: m[0])
    bands: list[dict] = []
    for i, (start, code, label) in enumerate(milestones):
        end = milestones[i + 1][0] if i + 1 < len(milestones) else None
        bands.append({"state": code, "label": label, "start": start, "end": end})
    if not bands and events:
        bands.append({
            "state": "observed",
            "label": "有记录",
            "start": events[0]["date"],
            "end": events[-1]["date"],
        })
    _ = row
    return bands


def project_entity(table: pa.Table, entity_column: str, entity_id: str) -> dict:
    if entity_column not in table.column_names:
        raise ValueError("Unknown entity column")
    needle = entity_id.strip()
    indices = [
        i for i, v in enumerate(table.column(entity_column).to_pylist())
        if _present(v) and str(v).strip() == needle
    ]
    if not indices:
        raise ValueError("Entity not found")

    all_events: list[dict] = []
    attrs: dict[str, str] = {}
    attr_keys = (
        "本人姓名",
        "name",
        "基线_性别",
        "基线_gender",
        "性别",
        "gender",
        "主诊断",
        "main_diagnosis",
        "主诊断ICD10名称",
        "icd10_name",
    )
    for index in indices:
        row = _row_dict(table, index)
        all_events.extend(_build_events(row, index))
        for key in attr_keys:
            if key in row and _present(row[key]) and key not in attrs:
                attrs[key] = row[key].strip()

    seen: set[tuple] = set()
    events: list[dict] = []
    for e in sorted(all_events, key=lambda x: (x["date"], x["kind"], x["title"])):
        key = (e["kind"], e["date"], e["title"])
        if key in seen:
            continue
        seen.add(key)
        events.append(e)

    row0 = _row_dict(table, indices[0])
    states = _build_states(events, row0)
    span = None
    if len(events) >= 2:
        span = (
            date.fromisoformat(events[-1]["date"]) - date.fromisoformat(events[0]["date"])
        ).days

    return {
        "entity_id": needle,
        "entity_column": entity_column,
        "attributes": [{"label": k, "value": v} for k, v in attrs.items()],
        "events": events,
        "states": states,
        "summary": {
            "source_rows": len(indices),
            "event_count": len(events),
            "state_count": len(states),
            "span_days": span,
            "kinds": sorted({e["kind"] for e in events}),
        },
        "hint": (
            "基于宽表同行日期列投影；无日期的值不上轴。"
            if events
            else "该行未找到可解析的日期事件列。"
        ),
    }


def configuration(table: pa.Table) -> dict:
    entity = prefer_entity_column(table.column_names)
    date_cols = []
    for name in table.column_names:
        low = name.casefold()
        if any(s in low for s in _SKIP_DATE_COLS):
            continue
        if any(n in name for n in ("日期", "时间", "date", "time", "出生", "birth")):
            date_cols.append(name)
    return {
        "entity_column": entity,
        "columns": table.column_names,
        "date_columns": date_cols,
        "row_count": table.num_rows,
        "hint": "选择患者后，从同行日期列生成事件轴与状态带（不依赖本体）。",
    }
