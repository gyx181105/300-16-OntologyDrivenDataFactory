"""
ODGE 2.0 BGE Reranker Provider。

使用真实 BGE-Reranker-v2-m3。

通过 Cross-Encoder 对字段语义文档
与候选本体概念进行联合编码和评分。

注意：
精排分数只用于候选排序，
不能直接作为本体映射正确概率。
"""

import math
import threading
import time

import numpy as np

from ..contracts import (
    ModelIdentity,
    ModelPrecision,
    ModelProvider,
    ModelTask,
    RerankCandidate,
    RerankItem,
    RerankResult,
)

from ..device import resolve_device


class BGERerankerProvider:

    def __init__(
        self,
        *,
        model_name: str = (
            "BAAI/bge-reranker-v2-m3"
        ),
        device: str = "auto",
        batch_size: int = 8,
        max_length: int = 1024,
        use_fp16: bool = False,
    ):

        if not 1 <= batch_size <= 128:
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
            model_id="odge-reranker-bge-v2",
            model_name=model_name,
            provider=ModelProvider.FLAGEMBEDDING,
            task=ModelTask.RERANK,
            precision=(
                ModelPrecision.FP16
                if use_fp16
                else ModelPrecision.FP32
            ),
        )

        self._model = None
        self._lock = threading.RLock()

    def _load_model(self):

        if self._model is not None:
            return self._model

        from FlagEmbedding import FlagReranker

        self._model = FlagReranker(
            self.identity.model_name,
            use_fp16=self.use_fp16,
            devices=self.device_info.device,
        )

        return self._model

    def rerank(
        self,
        query: str,
        candidates: list[RerankCandidate],
        *,
        top_k: int = 10,
    ) -> RerankResult:

        started = time.perf_counter()

        if not query.strip() or len(query) > 32768:
            raise ValueError("Invalid query")

        if not 1 <= top_k <= 100:
            raise ValueError("Invalid top_k")

        if len(candidates) > 100:
            raise ValueError(
                "Too many reranking candidates"
            )

        candidate_ids = [
            item.candidate_id
            for item in candidates
        ]

        if len(set(candidate_ids)) != len(candidate_ids):
            raise ValueError(
                "Duplicate candidate IDs"
            )

        if not candidates:

            return RerankResult(
                model=self.identity,
                items=[],
                elapsed_seconds=0,
            )

        pairs = []

        for candidate in candidates:

            if (
                not candidate.document.strip()
                or len(candidate.document) > 32768
            ):
                raise ValueError(
                    "Invalid candidate document"
                )

            pairs.append(
                [query, candidate.document]
            )

        with self._lock:

            model = self._load_model()

            raw_scores = model.compute_score(
                pairs,
                batch_size=self.batch_size,
                max_length=self.max_length,
                normalize=True,
            )

        scores = np.asarray(
            raw_scores,
            dtype=np.float64,
        ).reshape(-1)

        if len(scores) != len(candidates):
            raise RuntimeError(
                "Reranker result count mismatch"
            )

        ranked = []

        for candidate, score in zip(
            candidates,
            scores,
            strict=True,
        ):

            value = float(score)

            if (
                not math.isfinite(value)
                or not 0 <= value <= 1
            ):
                raise RuntimeError(
                    "Invalid reranker score"
                )

            ranked.append(
                (candidate.candidate_id, value)
            )

        # 分数相同时按概念 ID 排序，
        # 保持确定性的候选顺序。
        ranked.sort(
            key=lambda item: (
                -item[1],
                item[0],
            )
        )

        items = [
            RerankItem(
                candidate_id=candidate_id,
                score=score,
                rank=index + 1,
            )
            for index, (candidate_id, score)
            in enumerate(ranked[:top_k])
        ]

        return RerankResult(
            model=self.identity,
            items=items,
            elapsed_seconds=(
                time.perf_counter() - started
            ),
        )