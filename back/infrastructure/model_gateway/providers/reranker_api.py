"""
ODGE 2.0 远程 Reranker 模型适配器。

通过 SiliconFlow Rerank API
执行真实候选精排。

注意：
API 返回的 relevance_score
不等同于本体映射正确概率。
"""

import math
import time

from ..configuration import ModelConfig

from ..contracts import (
    ModelIdentity,
    ModelPrecision,
    ModelProvider,
    ModelTask,
    RerankCandidate,
    RerankItem,
    RerankResult,
)

from .api_client import ModelAPIClient


class RerankerAPIProvider:

    def __init__(
        self,
        config: ModelConfig,
        client: ModelAPIClient,
    ):

        if config.provider != "siliconflow":
            raise ValueError(
                "Unsupported reranker provider"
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
            provider=ModelProvider.SILICONFLOW,
            task=ModelTask.RERANK,
            precision=ModelPrecision.UNKNOWN,
        )

    def rerank(
        self,
        query: str,
        candidates: list[RerankCandidate],
        *,
        top_k: int = 10,
    ) -> RerankResult:

        started = time.perf_counter()

        if not query.strip():
            raise ValueError(
                "Empty reranking query"
            )

        if len(query) > 32768:
            raise ValueError(
                "Reranking query too long"
            )

        if not 1 <= top_k <= 100:
            raise ValueError(
                "Invalid top_k"
            )

        if len(candidates) > 100:
            raise ValueError(
                "Too many reranking candidates"
            )

        ids = [
            candidate.candidate_id
            for candidate in candidates
        ]

        if len(set(ids)) != len(ids):
            raise ValueError(
                "Duplicate candidate IDs"
            )

        if not candidates:

            return RerankResult(
                model=self.identity,
                items=[],
                elapsed_seconds=0,
            )

        for candidate in candidates:

            if (
                not candidate.document.strip()
                or len(candidate.document) > 32768
            ):
                raise ValueError(
                    "Invalid candidate document"
                )

        expected_count = min(
            top_k,
            len(candidates),
        )

        response = self.client.post(
            "rerank",
            {
                "model": self.config.model,
                "query": query,
                "documents": [
                    candidate.document
                    for candidate in candidates
                ],
                "top_n": expected_count,
                "return_documents": False,
            },
        )

        results = response.get("results")

        if not isinstance(results, list):
            raise RuntimeError(
                "Invalid reranking response"
            )

        if len(results) != expected_count:
            raise RuntimeError(
                "Reranking result count mismatch"
            )

        ranked = []

        seen = set()

        for item in results:

            index = item.get("index")

            score = float(
                item["relevance_score"]
            )

            if (
                type(index) is not int
                or not 0 <= index < len(candidates)
                or index in seen
                or not math.isfinite(score)
            ):
                raise RuntimeError(
                    "Invalid reranking result"
                )

            seen.add(index)

            ranked.append(
                (
                    candidates[index].candidate_id,
                    score,
                )
            )

        ranked.sort(
            key=lambda item: (
                -item[1],
                item[0],
            )
        )

        return RerankResult(
            model=self.identity,
            items=[
                RerankItem(
                    candidate_id=candidate_id,
                    score=score,
                    rank=index + 1,
                )
                for index, (
                    candidate_id,
                    score,
                ) in enumerate(ranked)
            ],
            elapsed_seconds=(
                time.perf_counter() - started
            ),
        )