"""LLM brief over structured course events via settings ModelGateway (semantic_llm).

Clinical summary must not invent dates/values. Observation series may be
synthetic for visualization only, constrained to the event date span.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from typing import Any

_SYSTEM = """你是临床病程解说与可视化助手。
规则：
1) summary / milestones / phases / highlight_ids / notes：只能基于输入事件归纳，禁止编造真实检验值或未出现的诊断/手术。
2) observation_series：允许生成「示意」多时点指标曲线，供可视化预览。日期必须落在输入事件最早与最晚 date 之间（含），value 为合理数值；每条序列 4–8 个点；1–2 条序列；source 必须为 "synthetic"。
只输出一个 JSON 对象，不要 Markdown。字段：
- summary: string，1–3 句中文病程摘要
- milestones: string[]，3–5 条关键里程碑
- phases: {name, start, end}[]，起止日期必须来自输入 events[].date
- highlight_ids: string[]，取自 events[].id，2–5 个
- notes: string[]，可选
- observation_series: [{label, unit, source, points:[{date, value}]}]
若信息不足，诚实说明，仍返回合法 JSON。"""


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("LLM did not return JSON object")
    return json.loads(text[start : end + 1])


def _parse_iso(day: str) -> date | None:
    try:
        return date.fromisoformat(day[:10])
    except ValueError:
        return None


def _fallback_observation_series(
    events: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Deterministic synthetic series when model omits observation_series."""
    dates = sorted({str(e.get("date")) for e in events if e.get("date")})
    if len(dates) < 2:
        return []
    start = _parse_iso(dates[0])
    end = _parse_iso(dates[-1])
    if not start or not end or end <= start:
        return []
    span = (end - start).days
    # 6 evenly spaced points including endpoints
    points = []
    for i in range(6):
        d = start + timedelta(days=round(span * i / 5))
        # Gentle decline then flat — illustrative only
        value = round(180 - i * 22 + (8 if i % 2 else 0), 1)
        points.append({"date": d.isoformat(), "value": value})
    # Seed with any numeric lab title if present
    lab = next((e for e in events if e.get("kind") == "lab"), None)
    label = "病程示意指标"
    if lab and lab.get("title"):
        name = str(lab["title"]).split("=")[0].strip()
        if name:
            label = f"{name[:24]}（示意）"
    return [{
        "label": label,
        "unit": "",
        "source": "synthetic",
        "points": points,
    }]


def _validate_observation_series(
    raw: Any,
    events: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    dated = [_parse_iso(str(e.get("date"))) for e in events if e.get("date")]
    dated = [d for d in dated if d]
    if len(dated) < 2:
        return _fallback_observation_series(events)
    lo, hi = min(dated), max(dated)

    out: list[dict[str, Any]] = []
    for series in raw or []:
        if not isinstance(series, dict):
            continue
        label = str(series.get("label") or "").strip()[:48]
        if not label:
            continue
        unit = str(series.get("unit") or "").strip()[:24]
        points_in = series.get("points") or []
        pts: list[dict[str, Any]] = []
        for p in points_in:
            if not isinstance(p, dict):
                continue
            day = _parse_iso(str(p.get("date") or ""))
            try:
                value = float(p.get("value"))
            except (TypeError, ValueError):
                continue
            if day is None or day < lo or day > hi:
                continue
            if not (value == value):  # NaN
                continue
            pts.append({"date": day.isoformat(), "value": round(value, 3)})
        # unique by date keep last
        by_date = {p["date"]: p for p in pts}
        pts = sorted(by_date.values(), key=lambda x: x["date"])
        if len(pts) < 3:
            continue
        out.append({
            "label": label,
            "unit": unit,
            "source": "synthetic",
            "points": pts[:10],
        })
        if len(out) >= 2:
            break

    return out or _fallback_observation_series(events)


def _validate(brief: dict[str, Any], events: list[dict[str, Any]]) -> dict[str, Any]:
    ids = {str(e["id"]) for e in events if e.get("id") is not None}
    dates = {str(e.get("date")) for e in events if e.get("date")}

    summary = str(brief.get("summary") or "").strip()[:800]
    milestones = [
        str(m).strip()[:200]
        for m in (brief.get("milestones") or [])
        if str(m).strip()
    ][:5]

    phases_out: list[dict[str, str]] = []
    for raw in brief.get("phases") or []:
        if not isinstance(raw, dict):
            continue
        name = str(raw.get("name") or "").strip()[:40]
        start = str(raw.get("start") or "").strip()[:32]
        end = str(raw.get("end") or start).strip()[:32]
        if not name or start not in dates:
            continue
        if end not in dates:
            end = start
        phases_out.append({"name": name, "start": start, "end": end})
        if len(phases_out) >= 6:
            break

    highlights = [
        str(h)
        for h in (brief.get("highlight_ids") or [])
        if str(h) in ids
    ][:5]

    notes = [
        str(n).strip()[:200]
        for n in (brief.get("notes") or [])
        if str(n).strip()
    ][:5]

    if not summary:
        summary = "模型未给出有效摘要；下方时间轴仍仅展示原始事件。"
    if not highlights and events:
        prefer = ("surgery", "visit", "followup", "diagnosis", "pathology")
        for kind in prefer:
            for e in events:
                if e.get("kind") == kind and e.get("id") not in highlights:
                    highlights.append(str(e["id"]))
                if len(highlights) >= 3:
                    break
            if len(highlights) >= 3:
                break

    observation_series = _validate_observation_series(
        brief.get("observation_series"), events
    )

    return {
        "summary": summary,
        "milestones": milestones,
        "phases": phases_out,
        "highlight_ids": highlights,
        "notes": notes,
        "observation_series": observation_series,
    }


def _coerce_brief(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        return _extract_json(raw)
    raise ValueError("LLM returned unexpected type")


def build_brief(
    *,
    entity_id: str,
    attributes: list[dict[str, Any]],
    events: list[dict[str, Any]],
) -> dict[str, Any]:
    """Call configured semantic_llm through ModelGateway (same as ontology builder)."""
    from infrastructure.model_gateway.configuration import load_models_config
    from infrastructure.model_gateway.endpoints import is_local_runtime
    from infrastructure.model_gateway.gateway import DataClassification, ModelGateway

    if not events:
        raise ValueError("No events to analyze")

    slim_events = []
    for i, e in enumerate(events[:40]):
        eid = str(e.get("id") or f"e{i}")
        slim_events.append({
            "id": eid,
            "kind": str(e.get("kind") or "")[:32],
            "date": str(e.get("date") or "")[:32],
            "title": str(e.get("title") or "")[:120],
            "detail": str(e.get("detail") or "")[:160],
        })
    slim_attrs = [
        {
            "label": str(a.get("label") or "")[:40],
            "value": str(a.get("value") or "")[:80],
        }
        for a in (attributes or [])[:12]
    ]

    dated = sorted({e["date"] for e in slim_events if e.get("date")})
    user_payload = {
        "entity_id": str(entity_id)[:128],
        "attributes": slim_attrs,
        "events": slim_events,
        "date_span": {"start": dated[0] if dated else None, "end": dated[-1] if dated else None},
        "instruction": (
            "highlight_ids 必须是 events.id 子集；"
            "observation_series 日期必须在 date_span 内，source=synthetic。"
        ),
    }

    config = load_models_config()
    slot = config.semantic_llm
    provider = slot.provider
    if not is_local_runtime(provider) and not config.security.external_api_enabled:
        raise PermissionError(
            "当前语义模型为云厂商，但外部 API 未开启；请在模型设置中启用或改用本地模型"
        )
    if not (slot.model or "").strip():
        raise RuntimeError("语义推理模型未配置：请到「设置 → 模型」填写 semantic_llm")

    with ModelGateway(config, classification=DataClassification.INTERNAL) as gateway:
        raw = gateway.reason_semantic(_SYSTEM, user_payload)

    parsed = _coerce_brief(raw)
    validated = _validate(parsed, slim_events)
    validated["entity_id"] = str(entity_id)
    validated["event_count"] = len(slim_events)
    validated["model"] = slot.model
    validated["provider"] = provider
    return validated
