"""
ODGE 2.0 远程 Embedding 模型适配器。

支持 OpenAI 兼容 /embeddings：
openai / siliconflow / vllm / llama_cpp 等。

远程 API 当前按 Dense Embedding 使用，
不伪造 Sparse Vector。
"""

import time

import numpy as np

from ..configuration import EmbeddingConfig

from ..contracts import (
    EmbeddingResult,
    EmbeddingVector,
    ModelIdentity,
    ModelPrecision,
    ModelProvider,
    ModelTask,
)

from .api_client import ModelAPIClient

SUPPORTED_EMBEDDING_PROVIDERS = frozenset(
    {
        "openai",
        "siliconflow",
        "vllm",
        "llama_cpp",
        "ollama",
        "dashscope",
        "deepseek",
    }
)

PROVIDER_ENUM = {
    "openai": ModelProvider.OPENAI,
    "siliconflow": ModelProvider.SILICONFLOW,
    "vllm": ModelProvider.VLLM,
    "llama_cpp": ModelProvider.LLAMA_CPP,
    "ollama": ModelProvider.OLLAMA,
    "dashscope": ModelProvider.DASHSCOPE,
    "deepseek": ModelProvider.DEEPSEEK,
}


class EmbeddingAPIProvider:

    def __init__(
        self,
        config: EmbeddingConfig,
        client: ModelAPIClient,
    ):

        if config.provider not in SUPPORTED_EMBEDDING_PROVIDERS:
            raise ValueError(
                "Unsupported embedding provider"
            )

        if client.provider != config.provider:
            raise ValueError(
                "Provider configuration mismatch"
            )

        self.config = config

        self.client = client

        self.identity = ModelIdentity(
            model_id=(
                f"{config.provider}:"
                f"{config.model}"
            ),
            model_name=config.model,
            provider=PROVIDER_ENUM[config.provider],
            task=ModelTask.EMBEDDING,
            precision=ModelPrecision.UNKNOWN,
        )

    def _normalize(
        self,
        values: list,
    ) -> list[float]:

        vector = np.asarray(
            values,
            dtype=np.float32,
        )

        if vector.shape != (
            self.config.dimension,
        ):
            raise RuntimeError(
                "Embedding dimension mismatch"
            )

        if not np.isfinite(vector).all():
            raise RuntimeError(
                "Invalid embedding vector"
            )

        norm = float(
            np.linalg.norm(vector)
        )

        if norm <= 0 or not np.isfinite(norm):
            raise RuntimeError(
                "Invalid embedding norm"
            )

        return (vector / norm).tolist()

    def encode(
        self,
        documents: list[str],
    ) -> EmbeddingResult:

        started = time.perf_counter()

        if len(documents) > 2048:
            raise ValueError(
                "Too many embedding documents"
            )

        for document in documents:

            if (
                not isinstance(document, str)
                or not document.strip()
                or len(document) > 32768
            ):
                raise ValueError(
                    "Invalid embedding document"
                )

        vectors = []

        batch_size = self.config.batch_size

        for start in range(
            0,
            len(documents),
            batch_size,
        ):

            batch = documents[
                start:start + batch_size
            ]

            response = self.client.post(
                "embeddings",
                {
                    "model": self.config.model,
                    "input": batch,
                    "encoding_format": "float",
                },
            )

            data = response.get("data")

            if not isinstance(data, list):
                raise RuntimeError(
                    "Invalid embedding response"
                )

            if len(data) != len(batch):
                raise RuntimeError(
                    "Embedding count mismatch"
                )

            indexed = {}

            for item in data:

                index = item.get("index")

                if (
                    type(index) is not int
                    or not 0 <= index < len(batch)
                    or index in indexed
                ):
                    raise RuntimeError(
                        "Invalid embedding index"
                    )

                indexed[index] = self._normalize(
                    item["embedding"]
                )

            # 根据 API 返回的 index 恢复输入顺序，
            # 不能假设服务端返回顺序固定。
            for index in range(len(batch)):

                vectors.append(
                    EmbeddingVector(
                        dense=indexed[index],
                        sparse={},
                    )
                )

        return EmbeddingResult(
            model=self.identity,
            dimension=self.config.dimension,
            vectors=vectors,
            elapsed_seconds=(
                time.perf_counter() - started
            ),
        )