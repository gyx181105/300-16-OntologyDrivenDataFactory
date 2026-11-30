"""
模型 Provider 端点解析。

云厂商使用固定 HTTPS 地址。
本机 OpenAI 兼容服务（ollama / vllm / llama_cpp）
仅允许 http://127.0.0.1 或 localhost。
"""

from __future__ import annotations

from urllib.parse import urlparse

FIXED_PROVIDER_ENDPOINTS: dict[str, str] = {
    "openai": "https://api.openai.com/v1",
    "siliconflow": "https://api.siliconflow.cn/v1",
    "dashscope": (
        "https://dashscope.aliyuncs.com/compatible-mode/v1"
    ),
    "deepseek": "https://api.deepseek.com/v1",
}

DEFAULT_LOCAL_BASE_URLS: dict[str, str] = {
    "ollama": "http://127.0.0.1:11434/v1",
    "vllm": "http://127.0.0.1:8000/v1",
    "llama_cpp": "http://127.0.0.1:8080/v1",
}

LOCAL_HTTP_PROVIDERS = frozenset(DEFAULT_LOCAL_BASE_URLS)
CLOUD_PROVIDERS = frozenset(FIXED_PROVIDER_ENDPOINTS)
# FlagEmbedding 进程内推理
LOCAL_PROCESS_PROVIDERS = frozenset({"local"})

OPENAI_COMPAT_PROVIDERS = CLOUD_PROVIDERS | LOCAL_HTTP_PROVIDERS

ALLOWED_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost"})


def is_local_runtime(provider: str) -> bool:
    return provider in LOCAL_HTTP_PROVIDERS or provider in LOCAL_PROCESS_PROVIDERS


def requires_api_key(provider: str) -> bool:
    return provider in CLOUD_PROVIDERS


def supports_base_url(provider: str) -> bool:
    return provider in LOCAL_HTTP_PROVIDERS


def normalize_openai_base_url(
    provider: str,
    base_url: str | None,
) -> str:
    if provider in FIXED_PROVIDER_ENDPOINTS:
        return FIXED_PROVIDER_ENDPOINTS[provider]

    if provider not in LOCAL_HTTP_PROVIDERS:
        raise ValueError(
            f"Unsupported API provider: {provider}"
        )

    raw = (
        base_url or DEFAULT_LOCAL_BASE_URLS[provider]
    ).strip().rstrip("/")

    parsed = urlparse(raw)
    if parsed.scheme != "http":
        raise ValueError(
            f"{provider} base_url must use http on localhost"
        )
    if parsed.hostname not in ALLOWED_LOCAL_HOSTS:
        raise ValueError(
            f"{provider} base_url host must be localhost"
        )
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError(f"Invalid {provider} base_url")

    path = parsed.path.rstrip("/") or "/v1"
    if not path.endswith("/v1"):
        # Accept root and normalize to /v1 for OpenAI-compatible APIs.
        if path in ("", "/"):
            path = "/v1"
        else:
            raise ValueError(
                f"{provider} base_url path must be /v1 "
                f"(got {parsed.path!r})"
            )

    port = parsed.port
    host = parsed.hostname
    if port is None:
        return f"http://{host}{path}"
    return f"http://{host}:{port}{path}"
