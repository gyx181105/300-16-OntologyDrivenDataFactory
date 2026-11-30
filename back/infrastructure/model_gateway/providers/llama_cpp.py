"""
ODGE 2.0 llama.cpp 模型服务适配器。

支持通过 OpenAI-compatible API
访问本地 GGUF 量化模型。

安全约束：
- 只允许本地回环地址。
- 不允许自动跟随重定向。
- 不使用系统代理。
- 拒绝不完整的 JSON 输出。
"""

import json
import threading

from urllib.parse import urlparse

import httpx


class LlamaCppProvider:

    def __init__(
        self,
        *,
        base_url: str = (
            "http://127.0.0.1:8080/v1"
        ),
        model: str = "Qwen3-8B",
        timeout: float = 120.0,
        max_tokens: int = 2048,
    ):

        parsed = urlparse(base_url)

        if (
            parsed.scheme != "http"
            or parsed.hostname not in {
                "127.0.0.1",
                "::1",
            }
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or parsed.path.rstrip("/") != "/v1"
        ):
            raise ValueError(
                "Only local llama.cpp API is allowed"
            )

        if not 128 <= max_tokens <= 8192:
            raise ValueError(
                "Invalid max token limit"
            )

        self.base_url = base_url.rstrip("/")
        self.model = model
        self.max_tokens = max_tokens

        self._lock = threading.RLock()

        self.client = httpx.Client(
            timeout=httpx.Timeout(
                timeout,
                connect=10.0,
            ),
            follow_redirects=False,
            trust_env=False,
        )

    def complete_json(
        self,
        system_prompt: str,
        payload: dict,
    ) -> dict:

        serialized = json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False,
        )

        if len(serialized) > 100000:
            raise ValueError(
                "Reasoning payload exceeds limit"
            )

        body = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": serialized,
                },
            ],
            "temperature": 0.0,
            "max_tokens": self.max_tokens,
            "stream": False,
            "response_format": {
                "type": "json_object",
            },
        }

        with self._lock:

            try:

                response = self.client.post(
                    (
                        f"{self.base_url}"
                        "/chat/completions"
                    ),
                    json=body,
                )

                response.raise_for_status()

                result = response.json()

                choice = result["choices"][0]

                if choice.get("finish_reason") != "stop":
                    raise ValueError(
                        "Incomplete model response"
                    )

                content = choice["message"]["content"]

                parsed = json.loads(content)

                if not isinstance(parsed, dict):
                    raise ValueError(
                        "Expected JSON object"
                    )

                return parsed

            except (
                httpx.HTTPError,
                ValueError,
                KeyError,
                TypeError,
                IndexError,
            ) as exc:

                raise RuntimeError(
                    "Local model inference failed"
                ) from None

    def close(self):

        with self._lock:
            self.client.close()

    def __enter__(self):
        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):
        self.close()