"""
ODGE 2.0 Model Gateway。

模型网关负责：
1. 统一模型访问接口。
2. 延迟初始化。
3. 模型资源生命周期管理。
4. 外部模型访问控制。
5. 业务层与模型实现解耦。

模型网关不负责最终语义映射决策。
"""

import threading

from dataclasses import dataclass
from enum import StrEnum

from .contracts import (
    EmbeddingResult,
    RerankCandidate,
    RerankResult,
)

from .providers.bge import BGEM3Provider

from .providers.reranker import (
    BGERerankerProvider,
)

from .providers.llama_cpp import (
    LlamaCppProvider,
)


class DataClassification(StrEnum):
    """数据安全分类。"""

    SYNTHETIC = "synthetic"
    INTERNAL = "internal"
    SENSITIVE = "sensitive"


@dataclass(frozen=True)
class GatewayConfig:

    device: str = "auto"

    embedding_batch_size: int = 16

    reranker_batch_size: int = 8

    use_fp16: bool = False

    local_llm_url: str = (
        "http://127.0.0.1:8080/v1"
    )

    local_llm_model: str = "Qwen3-8B"

    expert_llm_model: str = "deepseek-chat"

    # 默认禁止外部模型调用。
    external_api_enabled: bool = False


class ModelGateway:

    def __init__(
        self,
        config: GatewayConfig | None = None,
    ):

        self.config = config or GatewayConfig()

        self._embedding = None
        self._reranker = None
        self._local_llm = None
        self._expert_llm = None

        self._closed = False

        self._lock = threading.RLock()

    def _ensure_open(self):

        if self._closed:
            raise RuntimeError(
                "Model gateway is closed"
            )

    def embed(
        self,
        documents: list[str],
    ) -> EmbeddingResult:

        with self._lock:

            self._ensure_open()

            if self._embedding is None:

                self._embedding = BGEM3Provider(
                    device=self.config.device,
                    batch_size=(
                        self.config.embedding_batch_size
                    ),
                    use_fp16=self.config.use_fp16,
                )

            return self._embedding.encode(
                documents
            )

    def rerank(
        self,
        query: str,
        candidates: list[RerankCandidate],
        *,
        top_k: int = 10,
    ) -> RerankResult:

        with self._lock:

            self._ensure_open()

            if self._reranker is None:

                self._reranker = BGERerankerProvider(
                    device=self.config.device,
                    batch_size=(
                        self.config.reranker_batch_size
                    ),
                    use_fp16=self.config.use_fp16,
                )

            return self._reranker.rerank(
                query,
                candidates,
                top_k=top_k,
            )

    def reason_local(
        self,
        system_prompt: str,
        payload: dict,
    ) -> dict:

        with self._lock:

            self._ensure_open()

            if self._local_llm is None:

                self._local_llm = LlamaCppProvider(
                    base_url=(
                        self.config.local_llm_url
                    ),
                    model=(
                        self.config.local_llm_model
                    ),
                )

            return self._local_llm.complete_json(
                system_prompt,
                payload,
            )

    def reason_expert(
        self,
        system_prompt: str,
        payload: dict,
        *,
        classification: DataClassification,
    ) -> dict:

        # 当前只开放合成数据的专家模型推理。
        # 医院真实数据不得通过此入口发送。
        if not self.config.external_api_enabled:

            raise PermissionError(
                "External model access is disabled"
            )

        if classification is not DataClassification.SYNTHETIC:

            raise PermissionError(
                "Only synthetic data may use expert API"
            )

        with self._lock:

            self._ensure_open()

            if self._expert_llm is None:

                # 复用现有经过真实 API 验证的实现。
                from infrastructure.llm.deepseek import (
                    DeepSeekProvider,
                )

                self._expert_llm = DeepSeekProvider(
                    model=self.config.expert_llm_model,
                    max_requests=200,
                    max_tokens=4096,
                )

            return self._expert_llm.complete_json(
                system_prompt,
                payload,
            )

    def close(self):

        with self._lock:

            if self._closed:
                return

            if self._local_llm is not None:
                self._local_llm.close()

            if self._expert_llm is not None:
                self._expert_llm.close()

            self._embedding = None
            self._reranker = None
            self._local_llm = None
            self._expert_llm = None

            self._closed = True

    def __enter__(self):
        self._ensure_open()
        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):
        self.close()