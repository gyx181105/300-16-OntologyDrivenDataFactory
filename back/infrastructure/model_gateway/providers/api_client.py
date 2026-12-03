"""
ODGE 2.0 通用模型 API 客户端。

提供：
- HTTP 连接池
- 请求超时
- 有限重试
- 请求预算
- Token 统计
- 安全的错误处理
- API Key 管理

禁止：
- 无限重试
- 自动跟随重定向
- 记录原始请求内容
- 记录 API Key
- 任意外部 URL 请求
"""

import json
import threading
import time

from dataclasses import dataclass, asdict

import httpx

from pydantic import SecretStr

from ..endpoints import (
    OPENAI_COMPAT_PROVIDERS,
    normalize_openai_base_url,
)


class ModelAPIError(RuntimeError):
    """统一模型 API 异常。"""


# 兼容旧引用；权威定义见 endpoints.py
PROVIDER_ENDPOINTS = {
    "openai": "https://api.openai.com/v1",
    "siliconflow": "https://api.siliconflow.cn/v1",
    "dashscope": (
        "https://dashscope.aliyuncs.com"
        "/compatible-mode/v1"
    ),
    "deepseek": "https://api.deepseek.com/v1",
    "ollama": "http://127.0.0.1:11434/v1",
    "vllm": "http://127.0.0.1:8000/v1",
    "llama_cpp": "http://127.0.0.1:8080/v1",
}


ALLOWED_ENDPOINTS = {
    "embeddings",
    "rerank",
    "chat/completions",
}


@dataclass
class APIUsage:

    requests: int = 0

    successful_requests: int = 0

    failed_requests: int = 0

    prompt_tokens: int = 0

    completion_tokens: int = 0

    total_tokens: int = 0

    elapsed_seconds: float = 0.0


class ModelAPIClient:

    def __init__(
        self,
        *,
        provider: str,
        api_key: SecretStr,
        base_url: str | None = None,
        timeout: float = 120,
        max_retries: int = 2,
        max_requests: int = 10000,
        slot: str = "unknown",
        model: str = "unknown",
    ):

        if provider not in OPENAI_COMPAT_PROVIDERS:
            raise ValueError(
                "Unsupported API provider"
            )

        if not 0 <= max_retries <= 5:
            raise ValueError(
                "Invalid retry limit"
            )

        if not 1 <= max_requests <= 100000:
            raise ValueError(
                "Invalid request budget"
            )

        self.provider = provider
        self.slot = (slot or "unknown").strip() or "unknown"
        self.model = (model or "unknown").strip() or "unknown"

        self.base_url = normalize_openai_base_url(
            provider,
            base_url,
        )

        self.max_retries = max_retries

        self.max_requests = max_requests

        self.usage = APIUsage()

        self._lock = threading.RLock()

        self.client = httpx.Client(
            timeout=httpx.Timeout(
                timeout,
                connect=10,
            ),
            follow_redirects=False,
            trust_env=False,
            headers={
                "Authorization": (
                    "Bearer "
                    + api_key.get_secret_value()
                ),
                "Content-Type": "application/json",
            },
            limits=httpx.Limits(
                max_connections=10,
                max_keepalive_connections=5,
            ),
        )

    def _record_usage(
        self,
        response: dict,
        *,
        endpoint: str,
        model: str | None = None,
        elapsed_ms: float = 0.0,
    ):

        usage = response.get("usage") or {}

        if not isinstance(usage, dict):
            usage = {}

        prompt_tokens = 0
        completion_tokens = 0
        total_tokens = 0

        for key in (
            "prompt_tokens",
            "completion_tokens",
            "total_tokens",
        ):

            value = usage.get(key, 0)

            if type(value) is int and value >= 0:

                setattr(
                    self.usage,
                    key,
                    getattr(self.usage, key)
                    + value,
                )
                if key == "prompt_tokens":
                    prompt_tokens = value
                elif key == "completion_tokens":
                    completion_tokens = value
                else:
                    total_tokens = value

        from ..usage_ledger import record_usage

        record_usage(
            provider=self.provider,
            slot=self.slot,
            model=(model or self.model or "unknown"),
            endpoint=endpoint,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            elapsed_ms=elapsed_ms,
            status="ok",
        )

    def post(
        self,
        endpoint: str,
        payload: dict,
    ) -> dict:

        if endpoint not in ALLOWED_ENDPOINTS:
            raise ValueError(
                "Unsupported API endpoint"
            )

        encoded = json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        if len(encoded) > 2 * 1024 * 1024:
            raise ValueError(
                "API request exceeds size limit"
            )

        with self._lock:

            for attempt in range(
                self.max_retries + 1
            ):

                if (
                    self.usage.requests
                    >= self.max_requests
                ):
                    raise ModelAPIError(
                        "API request budget exhausted"
                    )

                self.usage.requests += 1

                started = time.perf_counter()
                elapsed_ms = 0.0

                retryable = False

                try:

                    response = self.client.post(
                        f"{self.base_url}/{endpoint}",
                        content=encoded,
                    )

                    retryable = (
                        response.status_code
                        in {
                            429,
                            500,
                            502,
                            503,
                            504,
                        }
                    )

                    response.raise_for_status()

                    result = response.json()

                    if not isinstance(result, dict):
                        raise ValueError(
                            "Expected JSON object"
                        )

                    elapsed_ms = (
                        time.perf_counter() - started
                    ) * 1000.0

                    request_model = payload.get("model")
                    self._record_usage(
                        result,
                        endpoint=endpoint,
                        model=(
                            request_model
                            if isinstance(request_model, str)
                            else None
                        ),
                        elapsed_ms=elapsed_ms,
                    )

                    self.usage.successful_requests += 1

                    return result

                except httpx.TransportError:

                    retryable = True

                except httpx.HTTPStatusError:

                    pass

                except (ValueError, TypeError):

                    retryable = False

                finally:

                    if elapsed_ms <= 0:
                        elapsed_ms = (
                            time.perf_counter() - started
                        ) * 1000.0
                    self.usage.elapsed_seconds += (
                        elapsed_ms / 1000.0
                    )

                self.usage.failed_requests += 1

                if (
                    not retryable
                    or attempt >= self.max_retries
                ):
                    break

                time.sleep(
                    min(2 ** attempt, 8)
                )

        raise ModelAPIError(
            f"{self.provider} API request failed: "
            f"{endpoint}"
        )

    def usage_report(self) -> dict:

        with self._lock:
            return asdict(self.usage)

    def close(self):

        with self._lock:
            self.client.close()