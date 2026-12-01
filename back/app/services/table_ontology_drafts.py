"""整表本体草案持久化：按项目+数据集保存最新一份，供离开页面后恢复。"""
from __future__ import annotations

import json
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SAFE = re.compile(r"^[A-Za-z0-9._-]{1,80}$")


def drafts_dir(ontology_root: Path) -> Path:
    path = ontology_root / "table-drafts"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _draft_path(root: Path, project_id: str, dataset_id: str) -> Path:
    if not _SAFE.match(project_id) or not _SAFE.match(dataset_id):
        # UUID 等常见 id 允许；否则做安全转写
        project_id = re.sub(r"[^A-Za-z0-9._-]+", "_", project_id)[:80] or "project"
        dataset_id = re.sub(r"[^A-Za-z0-9._-]+", "_", dataset_id)[:80] or "dataset"
    folder = drafts_dir(root) / project_id
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{dataset_id}.json"


def save_table_ontology_draft(
    ontology_root: Path,
    *,
    project_id: str,
    dataset_id: str,
    content_hash: str,
    sample_limit: int,
    result: dict[str, Any],
) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    path = _draft_path(ontology_root, project_id, dataset_id)
    existing = None
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            existing = None
    payload = {
        "project_id": project_id,
        "dataset_id": dataset_id,
        "content_hash": content_hash,
        "sample_limit": sample_limit,
        "created_at": (existing or {}).get("created_at") or now,
        "updated_at": now,
        "status": "draft",
        "result": result,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
    ) as handle:
        handle.write(text)
        temp_name = handle.name
    Path(temp_name).replace(path)
    return {**payload, "stale": False}


def load_table_ontology_draft(
    ontology_root: Path,
    *,
    project_id: str,
    dataset_id: str,
    content_hash: str | None = None,
) -> dict[str, Any] | None:
    path = _draft_path(ontology_root, project_id, dataset_id)
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(raw, dict) or not isinstance(raw.get("result"), dict):
        return None
    stale = False
    if content_hash is not None:
        stale = raw.get("content_hash") != content_hash
    return {
        "project_id": raw.get("project_id", project_id),
        "dataset_id": raw.get("dataset_id", dataset_id),
        "content_hash": raw.get("content_hash"),
        "sample_limit": raw.get("sample_limit"),
        "created_at": raw.get("created_at"),
        "updated_at": raw.get("updated_at"),
        "status": raw.get("status", "draft"),
        "stale": stale,
        "result": raw["result"],
    }
