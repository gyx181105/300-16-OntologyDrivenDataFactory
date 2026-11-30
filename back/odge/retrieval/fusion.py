"""
ODGE 2.0 多通道候选融合。

Reciprocal Rank Fusion。

不依赖不同检索模型的原始分数尺度，
只根据候选排名进行融合。
"""

import math

from dataclasses import dataclass


@dataclass(frozen=True)
class RetrievalEvidence:

    channel: str

    concept_id: str

    rank: int

    score: float


@dataclass(frozen=True)
class FusedCandidate:

    concept_id: str

    score: float

    rank: int

    evidence: tuple[RetrievalEvidence, ...]


class RRFFusion:

    def __init__(
        self,
        *,
        k: int = 60,
        weights: dict[str, float] | None = None,
    ):

        if not 1 <= k <= 1000:
            raise ValueError(
                "Invalid RRF constant"
            )

        self.k = k

        self.weights = dict(
            weights
            or {
                "dense": 1.0,
                "lexical": 1.0,
                "graph": 0.8,
                "memory": 1.2,
            }
        )

        for value in self.weights.values():

            if (
                not math.isfinite(value)
                or value <= 0
            ):
                raise ValueError(
                    "Invalid channel weight"
                )

    def fuse(
        self,
        evidence: list[RetrievalEvidence],
        *,
        top_k: int = 100,
    ) -> list[FusedCandidate]:

        if not 1 <= top_k <= 500:
            raise ValueError(
                "Invalid fusion top_k"
            )

        grouped = {}

        seen = set()

        for item in evidence:

            if (
                item.rank < 1
                or not math.isfinite(item.score)
                or not item.concept_id
                or item.channel not in self.weights
            ):
                raise ValueError(
                    "Invalid retrieval evidence"
                )

            key = (
                item.channel,
                item.concept_id,
            )

            if key in seen:
                raise ValueError(
                    "Duplicate channel evidence"
                )

            seen.add(key)

            grouped.setdefault(
                item.concept_id,
                [],
            ).append(item)

        ranked = []

        for concept_id, items in grouped.items():

            score = sum(
                self.weights[item.channel]
                / (self.k + item.rank)
                for item in items
            )

            ranked.append(
                (
                    concept_id,
                    score,
                    tuple(items),
                )
            )

        ranked.sort(
            key=lambda item: (
                -item[1],
                item[0],
            )
        )

        return [
            FusedCandidate(
                concept_id=concept_id,
                score=score,
                rank=index + 1,
                evidence=items,
            )
            for index, (
                concept_id,
                score,
                items,
            ) in enumerate(ranked[:top_k])
        ]