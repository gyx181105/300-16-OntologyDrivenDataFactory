"""
ODGE 2.0 BGE-M3 Embedding Provider。

使用真实 BAAI/bge-m3 模型。

支持：
1. 1024 维稠密向量。
2. Sparse lexical weights。
3. 批量编码。
4. CPU / MPS / CUDA。
5. 延迟加载。
6. 线程安全的模型初始化和推理。

不使用随机向量或 Hash Encoder
模拟真实 Embedding。
"""

import math
import threading
import time

import numpy as np

from ..contracts import (
    EmbeddingResult,
    EmbeddingVector,
    ModelIdentity,
    ModelPrecision,
    ModelProvider,
    ModelTask,
)

from ..device import resolve_device


class BGEM3Provider:

    DIMENSION = 1024

    def __init__(
        self,
        *,
        model_name: str = "BAAI/bge-m3",
        device: str = "auto",
        batch_size: int = 16,
        max_length: int = 1024,
        use_fp16: bool = False,
    ):

        if not 1 <= batch_size <= 256:
            raise ValueError("Invalid batch size")

        if not 32 <= max_length <= 8192:
            raise ValueError("Invalid max length")

        self.device_info = resolve_device(device)

        if (
            use_fp16
            and not self.device_info.supports_fp16
        ):
            raise ValueError(
                "FP16 is unsupported on this device"
            )

        self.batch_size = batch_size
        self.max_length = max_length
        self.use_fp16 = use_fp16

        self.identity = ModelIdentity(
            model_id="odge-embedding-bge-m3",
            model_name=model_name,
            provider=ModelProvider.FLAGEMBEDDING,
            task=ModelTask.EMBEDDING,
            precision=(
                ModelPrecision.FP16
                if use_fp16
                else ModelPrecision.FP32
            ),
        )

        # 避免应用启动时立即加载大型模型。
        self._model = None

        # 单实例串行推理，避免本地设备资源竞争。
        self._lock = threading.RLock()

    def _load_model(self):

        if self._model is not None:
            return self._model

        from FlagEmbedding import BGEM3FlagModel

        self._model = BGEM3FlagModel(
            self.identity.model_name,
            use_fp16=self.use_fp16,
            devices=self.device_info.device,
        )

        return self._model

    @staticmethod
    def _normalize_dense(
        vector,
    ) -> list[float]:

        array = np.asarray(
            vector,
            dtype=np.float32,
        )

        if array.shape != (1024,):
            raise RuntimeError(
                "Unexpected BGE-M3 vector dimension"
            )

        if not np.isfinite(array).all():
            raise RuntimeError(
                "Invalid dense vector"
            )

        norm = float(np.linalg.norm(array))

        if norm <= 0 or not math.isfinite(norm):
            raise RuntimeError(
                "Invalid vector norm"
            )

        return (array / norm).tolist()

    @staticmethod
    def _normalize_sparse(
        weights: dict,
    ) -> dict[int, float]:

        result = {}

        for token_id, weight in weights.items():

            index = int(token_id)
            value = float(weight)

            if (
                index < 0
                or not math.isfinite(value)
                or value < 0
            ):
                raise RuntimeError(
                    "Invalid sparse vector"
                )

            if value > 0:
                result[index] = value

        return result

    def encode(
        self,
        documents: list[str],
    ) -> EmbeddingResult:

        started = time.perf_counter()

        if not documents:

            return EmbeddingResult(
                model=self.identity,
                dimension=self.DIMENSION,
                vectors=[],
                elapsed_seconds=0,
            )

        if len(documents) > 2048:
            raise ValueError(
                "Too many documents in one request"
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

        with self._lock:

            model = self._load_model()

            output = model.encode(
                documents,
                batch_size=self.batch_size,
                max_length=self.max_length,
                return_dense=True,
                return_sparse=True,
                return_colbert_vecs=False,
            )

            dense_vectors = output["dense_vecs"]

            sparse_vectors = output[
                "lexical_weights"
            ]

            if (
                len(dense_vectors) != len(documents)
                or len(sparse_vectors) != len(documents)
            ):
                raise RuntimeError(
                    "Embedding result count mismatch"
                )

            vectors = []

            for dense, sparse in zip(
                dense_vectors,
                sparse_vectors,
                strict=True,
            ):

                vectors.append(
                    EmbeddingVector(
                        dense=self._normalize_dense(
                            dense
                        ),
                        sparse=self._normalize_sparse(
                            sparse
                        ),
                    )
                )

        return EmbeddingResult(
            model=self.identity,
            dimension=self.DIMENSION,
            vectors=vectors,
            elapsed_seconds=(
                time.perf_counter() - started
            ),
        )