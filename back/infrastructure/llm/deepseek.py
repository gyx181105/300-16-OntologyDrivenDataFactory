
"""
ODGE DeepSeek 模型服务适配器。

模块职责：
1. 封装 DeepSeek Chat Completion API。
2. 管理 API Key、模型名称和请求参数。
3. 支持 JSON 结构化输出。
4. 处理网络异常、限流和服务端错误。
5. 统计 Token 消耗、请求次数和推理耗时。

安全设计：
- API Key 只能通过环境变量读取。
- 不记录 API Key、Prompt 或模型原始响应。
- 固定官方 HTTPS API 地址。
- 不自动跟随 HTTP 重定向。
- 不允许无限重试或无限调用。
"""

import json
import os
import time

from dataclasses import dataclass
from dataclasses import asdict

import httpx


class LLMProviderError(RuntimeError):
    """统一模型服务异常。"""


@dataclass
class LLMUsage:
    """模型服务调用统计。"""

    requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    cache_hit_tokens: int = 0
    cache_miss_tokens: int = 0

    elapsed_seconds: float = 0.0


class DeepSeekProvider:
    """
    DeepSeek 官方 API 客户端。

    当前采用同步客户端，便于与现有
    ODGE 同步算法和 Benchmark 接口兼容。

    后续正式生产环境可以扩展为异步客户端。
    """

    API_URL = (
        "https://api.deepseek.com/chat/completions"
    )

    def __init__(
        self,
        *,
        model: str | None = None,
        timeout: float = 90.0,
        max_retries: int = 2,
        max_requests: int = 200,
        max_tokens: int = 4096,
    ):

        # 从环境变量读取密钥，不写入配置文件。
        api_key = os.getenv(
            "DEEPSEEK_API_KEY", ""
        ).strip()

        if not api_key:
            raise LLMProviderError(
                "DEEPSEEK_API_KEY is not configured"
            )

        self.model = model or os.getenv(
            "DEEPSEEK_MODEL",
            "deepseek-chat",
        )

        if not 1 <= max_requests <= 10000:
            raise ValueError("Invalid request limit")

        if not 0 <= max_retries <= 5:
            raise ValueError("Invalid retry limit")

        if not 128 <= max_tokens <= 8192:
            raise ValueError("Invalid token limit")

        self.max_retries = max_retries
        self.max_requests = max_requests
        self.max_tokens = max_tokens

        self.usage = LLMUsage()

        # 复用 HTTP 连接，避免每次请求重新握手。
        self.client = httpx.Client(
            timeout=httpx.Timeout(
                timeout,
                connect=10.0,
            ),
            follow_redirects=False,
            trust_env=False,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
        )

    def close(self):
        """释放 HTTP 连接资源。"""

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

    def usage_report(self) -> dict:
        """返回可序列化的调用统计。"""

        return asdict(self.usage)

    def _record_usage(self, response: dict):
        """累计服务端返回的 Token 使用量。"""

        usage = response.get("usage") or {}

        mapping = {
            "prompt_tokens": "prompt_tokens",
            "completion_tokens": "completion_tokens",
            "total_tokens": "total_tokens",
            "cache_hit_tokens":
                "prompt_cache_hit_tokens",
            "cache_miss_tokens":
                "prompt_cache_miss_tokens",
        }

        for attribute, key in mapping.items():

            value = usage.get(key, 0)

            if type(value) is int and value >= 0:
                setattr(
                    self.usage,
                    attribute,
                    getattr(self.usage, attribute)
                    + value,
                )

    def complete_json(
        self,
        system_prompt: str,
        payload: dict,
    ) -> dict:
        """
        执行一次 JSON 模式推理。

        system_prompt:
            受信任的系统级推理指令。

        payload:
            经过安全过滤的结构化字段元数据。

        返回：
            解析后的 JSON 对象。

        注意：
        JSON Mode 只保证输出格式倾向于 JSON，
        不保证输出符合 ODGE 的业务 Schema。
        后续仍然需要 Pydantic 验证。
        """

        body = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        payload,
                        ensure_ascii=False,
                    ),
                },
            ],
            "temperature": 0.0,
            "max_tokens": self.max_tokens,
            "stream": False,
            "response_format": {
                "type": "json_object",
            },
        }

        for attempt in range(
            self.max_retries + 1
        ):

            # 请求限制包含重试次数。
            if self.usage.requests >= self.max_requests:
                raise LLMProviderError(
                    "Model request budget exhausted"
                )

            self.usage.requests += 1

            started = time.perf_counter()

            retryable = False

            try:

                response = self.client.post(
                    self.API_URL,
                    json=body,
                )

                # 限流、网络网关异常等允许有限重试。
                retryable = response.status_code in {
                    429, 500, 502, 503, 504
                }

                response.raise_for_status()

                result = response.json()

                # 即使模型输出无法解析，
                # 服务端也可能已经产生 Token 费用。
                self._record_usage(result)

                choice = result["choices"][0]

                # 截断的 JSON 不能用于语义决策。
                if choice.get("finish_reason") != "stop":
                    raise ValueError(
                        "Incomplete model response"
                    )

                content = choice["message"]["content"]

                if not isinstance(content, str):
                    raise ValueError(
                        "Invalid response content"
                    )

                parsed = json.loads(content)

                if not isinstance(parsed, dict):
                    raise ValueError(
                        "Expected JSON object"
                    )

                self.usage.successful_requests += 1

                return parsed

            except httpx.TransportError:

                retryable = True

            except httpx.HTTPStatusError:

                # 不将完整 HTTP 异常内容写入日志，
                # 避免泄露请求或服务端敏感信息。
                pass

            except (
                ValueError,
                KeyError,
                IndexError,
                TypeError,
            ):

                # 输出格式异常不盲目重复请求。
                retryable = False

            finally:

                self.usage.elapsed_seconds += (
                    time.perf_counter() - started
                )

            self.usage.failed_requests += 1

            if (
                not retryable
                or attempt >= self.max_retries
            ):
                break

            # 简单指数退避，降低连续限流概率。
            time.sleep(
                min(2 ** attempt, 8)
            )

        raise LLMProviderError(
            "DeepSeek request failed"
        )
