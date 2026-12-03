"""Course AI brief — uses 设置→模型中的 semantic_llm."""
from __future__ import annotations

import json

import httpx
from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool

router = APIRouter(prefix="/course-ai", tags=["Course AI"])


@router.post("/brief")
async def course_ai_brief(request: Request, body: dict):
    """Analyze wide-row course events with configured semantic_llm."""
    from odge.course.ai_brief import build_brief

    entity_id = str(body.get("entity_id") or "").strip()
    events = body.get("events") or []
    attributes = body.get("attributes") or []
    if not entity_id:
        raise HTTPException(422, "entity_id required")
    if not isinstance(events, list) or not events:
        raise HTTPException(422, "events required")
    if len(events) > 80:
        raise HTTPException(422, "Too many events (max 80)")

    try:
        return await run_in_threadpool(
            build_brief,
            entity_id=entity_id,
            attributes=attributes if isinstance(attributes, list) else [],
            events=events,
        )
    except PermissionError as exc:
        raise HTTPException(403, str(exc)[:240]) from None
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)[:240]) from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)[:240]) from None
    except (httpx.HTTPError, KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise HTTPException(502, f"模型调用失败：{type(exc).__name__}: {exc}") from None
