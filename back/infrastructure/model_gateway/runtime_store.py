"""
模型运行时设置持久化。

配置与密钥写入 back/data/secrets/model_runtime.json，
不依赖 .env；文件权限尽量收紧为 0600。
"""

from __future__ import annotations

import json
import os
import threading
from copy import deepcopy
from pathlib import Path
from typing import Any

BACK_DIR = Path(__file__).resolve().parents[2]
SECRETS_DIR = BACK_DIR / "data" / "secrets"
RUNTIME_PATH = SECRETS_DIR / "model_runtime.json"

SLOTS = (
    "embedding",
    "reranker",
    "semantic_llm",
    "expert_llm",
)

_lock = threading.RLock()


def runtime_path() -> Path:
    return RUNTIME_PATH


def _empty_runtime() -> dict[str, Any]:
    return {"config": {}, "keys": {}}


def ensure_secrets_dir() -> Path:
    SECRETS_DIR.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(SECRETS_DIR, 0o700)
    except OSError:
        pass
    return SECRETS_DIR


def load_runtime() -> dict[str, Any]:
    with _lock:
        if not RUNTIME_PATH.is_file():
            return _empty_runtime()
        if RUNTIME_PATH.stat().st_size > 2 * 1024 * 1024:
            raise ValueError("Model runtime file is too large")
        with RUNTIME_PATH.open("r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, dict):
            raise ValueError("Invalid model runtime file")
        config = data.get("config")
        keys = data.get("keys")
        if config is not None and not isinstance(config, dict):
            raise ValueError("Invalid model runtime config")
        if keys is not None and not isinstance(keys, dict):
            raise ValueError("Invalid model runtime keys")
        return {
            "config": deepcopy(config or {}),
            "keys": {
                str(k): str(v)
                for k, v in (keys or {}).items()
                if isinstance(k, str) and isinstance(v, str) and v.strip()
            },
        }


def save_runtime(
    *,
    config: dict[str, Any],
    keys: dict[str, str],
) -> None:
    with _lock:
        ensure_secrets_dir()
        payload = {
            "config": config,
            "keys": {
                slot: value.strip()
                for slot, value in keys.items()
                if slot in SLOTS and value.strip()
            },
        }
        tmp = RUNTIME_PATH.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as file:
            json.dump(payload, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.replace(tmp, RUNTIME_PATH)
        try:
            os.chmod(RUNTIME_PATH, 0o600)
        except OSError:
            pass


def get_stored_key(slot: str) -> str | None:
    if slot not in SLOTS:
        return None
    value = load_runtime()["keys"].get(slot, "").strip()
    return value or None


def deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    """深度合并。overlay 中值为 None 的键会从结果中删除。"""

    result = deepcopy(base)
    for key, value in overlay.items():
        if value is None:
            result.pop(key, None)
            continue
        if (
            key in result
            and isinstance(result[key], dict)
            and isinstance(value, dict)
        ):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = deepcopy(value)
    return result
