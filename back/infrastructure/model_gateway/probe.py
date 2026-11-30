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


def probe_model_slot(slot: str) -> dict[str, Any]:
    if slot not in ALLOWED_SLOTS:
        raise ValueError(f"Unsupported model slot: {slot}")

    config = load_models_config()
    model_config: ModelConfig = getattr(config, slot)
    started = time.perf_counter()

    try:
        detail = _probe_config(slot, model_config)
        ok = True
        message = detail
        error = None
    except httpx.ConnectError:
        ok = False
        message = (
            f"Cannot reach {model_config.provider} "
            f"({model_config.model})"
        )
        error = "ConnectError"
    except Exception as exc:
        ok = False
        message = str(exc)[:300]
        error = type(exc).__name__

    return {
        "slot": slot,
        "provider": model_config.provider,
        "model": model_config.model,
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
) -> str:
    if config.provider in LOCAL_PROCESS_PROVIDERS:
        return _probe_local(slot, config)

    if (
        config.provider == "ollama"
        and slot == "embedding"
    ):
        return _probe_ollama_embed(config)

    if config.provider in OPENAI_COMPAT_PROVIDERS:
        return _probe_openai_compat(config, slot=slot)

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


def _probe_openai_compat(
    config: ModelConfig,
    *,
    slot: str,
) -> str:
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
            return (
                f"{config.provider} reachable · "
                f"/models ok · target {config.model}"
            )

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
