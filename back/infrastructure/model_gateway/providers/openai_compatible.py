"""
ODGE 2.0 通用结构化语言模型适配器。

支持 OpenAI 兼容 Chat Completions：
OpenAI / Ollama / vLLM / llama.cpp /
DeepSeek / DashScope / SiliconFlow 等。

统一使用 JSON 结构化输出。

模型输出必须经过后续业务 Schema 验证，
不能直接作为本体映射或治理执行指令。
"""

import json

from ..configuration import ModelConfig

from .api_client import ModelAPIClient


class OpenAICompatibleProvider:

    def __init__(
        self,
        config: ModelConfig,
        client: ModelAPIClient,
    ):

        if config.provider != client.provider:
            raise ValueError(
                "Provider configuration mismatch"
            )

        self.config = config

        self.client = client

    def complete_json(
        self,
        system_prompt: str,
        payload: dict,
    ) -> dict:

        if not system_prompt.strip():
            raise ValueError(
                "Empty system prompt"
            )

        serialized = json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False,
        )

        if len(serialized.encode("utf-8")) > 128000:
            raise ValueError(
                "Reasoning payload too large"
            )

        response = self.client.post(
            "chat/completions",
            {
                "model": self.config.model,

                "messages": [
                    {
                        "role": "system",
                        "content": (
                            system_prompt
                            + "\nReturn a valid JSON object."
                        ),
                    },
                    {
                        "role": "user",
                        "content": serialized,
                    },
                ],

                "temperature": 0.0,

                "max_tokens": (
                    self.config.max_tokens
                ),

                "stream": False,

                "response_format": {
                    "type": "json_object",
                },
            },
        )

        try:

            choice = response["choices"][0]

            if choice.get("finish_reason") != "stop":
                raise ValueError(
                    "Incomplete model response"
                )

            content = choice["message"]["content"]

            if not isinstance(content, str):
                raise ValueError(
                    "Invalid response content"
                )

            result = json.loads(content)

            if not isinstance(result, dict):
                raise ValueError(
                    "Expected JSON object"
                )

            return result

        except (
            ValueError,
            TypeError,
            KeyError,
            IndexError,
        ):

            raise RuntimeError(
                "Invalid structured model response"
            ) from None