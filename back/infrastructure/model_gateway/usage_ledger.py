"""
大模型调用 Token 消耗账本。

每次成功 HTTP 调用记录一次：
1. 结构化运行日志（便于 tail）
2. SQLite 持久化（供系统管理统计页）

注意：不记录 prompt / response 原文，避免敏感内容入账。
"""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.core.logging import get_logger

log = get_logger("llm_usage")

_lock = threading.RLock()
_db_path: Path | None = None
_table_ready = False


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def configure(db_path: Path | None = None) -> None:
    """绑定元数据库路径；应用启动时调用一次。"""

    global _db_path, _table_ready
    with _lock:
        if db_path is not None:
            _db_path = Path(db_path)
        elif _db_path is None:
            from app.core.config import get_settings

            _db_path = get_settings().database.path
        _table_ready = False


def _ensure_table(conn: sqlite3.Connection) -> None:
    global _table_ready
    if _table_ready:
        return
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS llm_usage_events (
            id TEXT PRIMARY KEY NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            provider TEXT NOT NULL,
            slot TEXT NOT NULL,
            model TEXT NOT NULL,
            endpoint TEXT NOT NULL,
            prompt_tokens INTEGER NOT NULL DEFAULT 0,
            completion_tokens INTEGER NOT NULL DEFAULT 0,
            total_tokens INTEGER NOT NULL DEFAULT 0,
            elapsed_ms REAL NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'ok'
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS ix_llm_usage_events_created_at "
        "ON llm_usage_events (created_at)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS ix_llm_usage_events_slot "
        "ON llm_usage_events (slot)"
    )
    _table_ready = True


def _connect() -> sqlite3.Connection:
    if _db_path is None:
        configure()
    assert _db_path is not None
    _db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(
        str(_db_path),
        timeout=5,
        check_same_thread=False,
    )
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


def record_usage(
    *,
    provider: str,
    slot: str,
    model: str,
    endpoint: str,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    total_tokens: int = 0,
    elapsed_ms: float = 0.0,
    status: str = "ok",
) -> None:
    """记录一次模型调用的 token 消耗。失败不影响主调用。"""

    pt = max(int(prompt_tokens or 0), 0)
    ct = max(int(completion_tokens or 0), 0)
    tt = max(int(total_tokens or 0), 0)
    if tt <= 0:
        tt = pt + ct

    provider = (provider or "unknown").strip() or "unknown"
    slot = (slot or "unknown").strip() or "unknown"
    model = (model or "unknown").strip() or "unknown"
    endpoint = (endpoint or "unknown").strip() or "unknown"
    status = (status or "ok").strip() or "ok"
    elapsed = max(float(elapsed_ms or 0.0), 0.0)

    log.info(
        "llm_call slot={} provider={} model={} endpoint={} "
        "prompt_tokens={} completion_tokens={} total_tokens={} "
        "elapsed_ms={:.1f} status={}",
        slot,
        provider,
        model,
        endpoint,
        pt,
        ct,
        tt,
        elapsed,
        status,
    )

    event_id = str(uuid4())
    now = _utc_now_iso()

    try:
        with _lock:
            conn = _connect()
            try:
                _ensure_table(conn)
                conn.execute(
                    """
                    INSERT INTO llm_usage_events (
                        id, created_at, updated_at,
                        provider, slot, model, endpoint,
                        prompt_tokens, completion_tokens, total_tokens,
                        elapsed_ms, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        event_id,
                        now,
                        now,
                        provider,
                        slot,
                        model,
                        endpoint,
                        pt,
                        ct,
                        tt,
                        elapsed,
                        status,
                    ),
                )
                conn.commit()
            finally:
                conn.close()
    except Exception as exc:  # noqa: BLE001 — telemetry must not break callers
        log.warning("llm_usage persist failed: {}", exc)


def summarize_usage(*, limit: int = 100) -> dict[str, Any]:
    """同步汇总（供 API 线程池调用）。"""

    limit = max(1, min(int(limit or 100), 500))
    empty = {
        "totals": {
            "calls": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "elapsed_ms": 0.0,
        },
        "by_slot": [],
        "by_model": [],
        "recent": [],
    }

    try:
        with _lock:
            if _db_path is None:
                configure()
            assert _db_path is not None
            if not _db_path.exists():
                return empty
            conn = _connect()
            try:
                _ensure_table(conn)
                conn.row_factory = sqlite3.Row

                total_row = conn.execute(
                    """
                    SELECT
                        COUNT(*) AS calls,
                        COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                        COALESCE(SUM(completion_tokens), 0) AS completion_tokens,
                        COALESCE(SUM(total_tokens), 0) AS total_tokens,
                        COALESCE(SUM(elapsed_ms), 0) AS elapsed_ms
                    FROM llm_usage_events
                    """
                ).fetchone()

                by_slot = conn.execute(
                    """
                    SELECT
                        slot,
                        COUNT(*) AS calls,
                        COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                        COALESCE(SUM(completion_tokens), 0) AS completion_tokens,
                        COALESCE(SUM(total_tokens), 0) AS total_tokens
                    FROM llm_usage_events
                    GROUP BY slot
                    ORDER BY total_tokens DESC, calls DESC
                    """
                ).fetchall()

                by_model = conn.execute(
                    """
                    SELECT
                        provider,
                        model,
                        COUNT(*) AS calls,
                        COALESCE(SUM(total_tokens), 0) AS total_tokens
                    FROM llm_usage_events
                    GROUP BY provider, model
                    ORDER BY total_tokens DESC, calls DESC
                    LIMIT 20
                    """
                ).fetchall()

                recent = conn.execute(
                    """
                    SELECT
                        id, created_at, provider, slot, model, endpoint,
                        prompt_tokens, completion_tokens, total_tokens,
                        elapsed_ms, status
                    FROM llm_usage_events
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            finally:
                conn.close()
    except Exception as exc:  # noqa: BLE001
        log.warning("llm_usage summarize failed: {}", exc)
        return empty

    return {
        "totals": {
            "calls": int(total_row["calls"] or 0),
            "prompt_tokens": int(total_row["prompt_tokens"] or 0),
            "completion_tokens": int(total_row["completion_tokens"] or 0),
            "total_tokens": int(total_row["total_tokens"] or 0),
            "elapsed_ms": float(total_row["elapsed_ms"] or 0.0),
        },
        "by_slot": [
            {
                "slot": row["slot"],
                "calls": int(row["calls"]),
                "prompt_tokens": int(row["prompt_tokens"]),
                "completion_tokens": int(row["completion_tokens"]),
                "total_tokens": int(row["total_tokens"]),
            }
            for row in by_slot
        ],
        "by_model": [
            {
                "provider": row["provider"],
                "model": row["model"],
                "calls": int(row["calls"]),
                "total_tokens": int(row["total_tokens"]),
            }
            for row in by_model
        ],
        "recent": [
            {
                "id": row["id"],
                "created_at": row["created_at"],
                "provider": row["provider"],
                "slot": row["slot"],
                "model": row["model"],
                "endpoint": row["endpoint"],
                "prompt_tokens": int(row["prompt_tokens"]),
                "completion_tokens": int(row["completion_tokens"]),
                "total_tokens": int(row["total_tokens"]),
                "elapsed_ms": float(row["elapsed_ms"]),
                "status": row["status"],
            }
            for row in recent
        ],
    }
