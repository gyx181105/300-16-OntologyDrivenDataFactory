"""
模型连通性探测。

仅用于系统设置页诊断，不写入业务缓存。
不返回密钥内容。
"""

from __future__ import annotations

import time
from typing import Any, Literal

import httpx

from .configuration import (
    ModelConfig,
    load_models_config,
)
from .endpoints import (
    CLOUD_PROVIDERS,
    LOCAL_HTTP_PROVIDERS,
    LOCAL_PROCESS_PROVIDERS,
    OPENAI_COMPAT_PROVIDERS,
    normalize_openai_base_url,
)
from .providers.ollama_embedding import (
    normalize_ollama_base_url,
)

SlotName = Literal[
    "embedding",
    "reranker",
    "semantic_llm",
    "expert_llm",
]

ALLOWED_SLOTS: frozenset[str] = frozenset(
    {
        "embedding",
        "reranker",
        "semantic_llm",
        "expert_llm",
    }
)


def _apply_override(
    config: ModelConfig,
    override: dict[str, Any] | None,
) -> tuple[ModelConfig, str | None]:
    """合并页面草稿；云厂商 / local 必须清掉遗留 base_url。

    返回 (配置, 可选草稿 API Key)。
    """
    if not override:
        return config, None
    data = config.model_dump(mode="json")
    draft_key: str | None = None
    for key in ("provider", "model", "base_url", "api_key"):
        if key not in override:
            continue
        value = override[key]
        if key == "api_key":
            if isinstance(value, str) and value.strip():
                draft_key = value.strip()
            continue
        if key == "base_url":
            if value is None or (isinstance(value, str) and not value.strip()):
                data["base_url"] = None
            else:
                data["base_url"] = str(value).strip()
            continue
        if isinstance(value, str):
            data[key] = value.strip()
        else:
            data[key] = value

    provider = data.get("provider")
    if provider in CLOUD_PROVIDERS or provider in LOCAL_PROCESS_PROVIDERS:
        data["base_url"] = None
    return ModelConfig.model_validate(data), draft_key


def probe_model_slot(
    slot: str,
    override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if slot not in ALLOWED_SLOTS:
        raise ValueError(f"Unsupported model slot: {slot}")

    config = load_models_config()
    started = time.perf_counter()
    provider = getattr(config, slot).provider
    model = getattr(config, slot).model

    try:
        model_config, draft_key = _apply_override(
            getattr(config, slot),
            override,
        )
        provider = model_config.provider
        model = model_config.model
        detail = _probe_config(
            slot,
            model_config,
            api_key_override=draft_key,
        )
        ok = True
        message = detail
        error = None
    except httpx.ConnectError:
        ok = False
        message = f"Cannot reach {provider} ({model})"
        error = "ConnectError"
    except Exception as exc:
        ok = False
        message = str(exc)[:300]
        error = type(exc).__name__

    return {
        "slot": slot,
        "provider": provider,
        "model": model,
        "ok": ok,
        "latency_ms": round(
            (time.perf_counter() - started) * 1000,
            1,
        ),
        "message": message,
        "error": error,
    }


def _probe_config(
    slot: str,
    config: ModelConfig,
    *,
    api_key_override: str | None = None,
) -> str:
    if config.provider in LOCAL_PROCESS_PROVIDERS:
        return _probe_local(slot, config)

    if (
        config.provider == "ollama"
        and slot == "embedding"
    ):
        return _probe_ollama_embed(config)

    if config.provider in OPENAI_COMPAT_PROVIDERS:
        return _probe_openai_compat(
            config,
            slot=slot,
            api_key_override=api_key_override,
        )

    raise ValueError(
        f"Unsupported provider for probe: {config.provider}"
    )


def _probe_ollama_embed(config: ModelConfig) -> str:
    # Native Ollama embed API uses host root, not /v1.
    base = normalize_ollama_base_url(config.base_url)
    with httpx.Client(
        timeout=httpx.Timeout(20, connect=5),
        follow_redirects=False,
        trust_env=False,
    ) as client:
        tags = client.get(f"{base}/api/tags")
        tags.raise_for_status()
        payload = tags.json()
        names = {
            str(item.get("name", "")).split(":", 1)[0]
            for item in (payload.get("models") or [])
            if isinstance(item, dict)
        }
        aliases = {
            str(item.get("name", ""))
            for item in (payload.get("models") or [])
            if isinstance(item, dict)
        }
        short = config.model.split(":", 1)[0]
        if short not in names and config.model not in aliases:
            raise RuntimeError(
                f"Ollama reachable, but model '{config.model}' "
                f"is not pulled; run: ollama pull {config.model}"
            )

        embed = client.post(
            f"{base}/api/embed",
            json={
                "model": config.model,
                "input": "odge-probe",
            },
        )
        embed.raise_for_status()
        data = embed.json()
        vectors = data.get("embeddings")
        if not isinstance(vectors, list) or not vectors:
            raise RuntimeError("Ollama embed returned empty vectors")

    return f"Ollama reachable · model {config.model} embed ok"


def _probe_local(slot: str, config: ModelConfig) -> str:
    try:
        import FlagEmbedding  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "FlagEmbedding is not installed"
        ) from exc

    if slot == "reranker":
        return (
            f"Local reranker deps ok · model {config.model} "
            "(weights load on first use)"
        )
    return (
        f"Local embedding deps ok · model {config.model} "
        "(weights load on first use)"
    )


def _listed_model_ids(payload: Any) -> list[str]:
    rows = []
    if isinstance(payload, dict):
        rows = payload.get("data") or payload.get("models") or []
    elif isinstance(payload, list):
        rows = payload
    ids: list[str] = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        for key in ("id", "name", "model"):
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                ids.append(value.strip())
                break
    return ids


def _match_served_model(configured: str, available: list[str]) -> str | None:
    """精确匹配，或允许量化后缀 / GGUF 派生名；不允许 8B 误匹配 3B。"""
    wanted = configured.strip()
    if not wanted:
        return None
    if wanted in available:
        return wanted
    wanted_base = wanted.split(":", 1)[0]
    for item in available:
        item_base = item.split(":", 1)[0]
        if item_base == wanted_base:
            return item
        if item_base.startswith(wanted_base) and len(item_base) > len(wanted_base):
            boundary = item_base[len(wanted_base)]
            if boundary in "-_/":
                return item
    return None


def _probe_openai_compat(
    config: ModelConfig,
    *,
    slot: str,
    api_key_override: str | None = None,
) -> str:
    if api_key_override:
        api_key = api_key_override
    else:
        api_key = config.get_api_key(slot=slot).get_secret_value()
    base = normalize_openai_base_url(
        config.provider,
        config.base_url,
    )
    with httpx.Client(
        timeout=httpx.Timeout(30, connect=10),
        follow_redirects=False,
        trust_env=False,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
    ) as client:
        listed = client.get(f"{base}/models")
        if listed.status_code < 400:
            available = _listed_model_ids(listed.json())
            matched = _match_served_model(config.model, available)
            if matched is not None:
                return (
                    f"{config.provider} reachable · "
                    f"model ok · requested {config.model} · served {matched}"
                )
            # 本机服务常会静默替换错误模型名，必须在此拦截。
            # 云厂商 /models 可能不含别名（如 deepseek-chat），改走真实调用校验。
            if config.provider in LOCAL_HTTP_PROVIDERS:
                preview = ", ".join(available[:8]) or "(empty)"
                raise RuntimeError(
                    f"{config.provider} reachable, but model "
                    f"'{config.model}' was not found in /models. "
                    f"Available: {preview}"
                )

        # 无 /models、或云厂商列表未命中：用配置的 model 做真实探测。
        if slot == "embedding":
            embed = client.post(
                f"{base}/embeddings",
                json={
                    "model": config.model,
                    "input": "odge-probe",
                    "encoding_format": "float",
                },
            )
            embed.raise_for_status()
            return (
                f"{config.provider} reachable · "
                f"embeddings probe ok · model {config.model}"
            )

        chat = client.post(
            f"{base}/chat/completions",
            json={
                "model": config.model,
                "messages": [
                    {
                        "role": "user",
                        "content": "ping",
                    }
                ],
                "max_tokens": 1,
                "temperature": 0,
                "stream": False,
            },
        )
        chat.raise_for_status()

    return (
        f"{config.provider} reachable · "
        f"chat probe ok · model {config.model}"
    )
