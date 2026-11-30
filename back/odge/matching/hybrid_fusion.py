
"""Explainable hybrid evidence fusion."""

from dataclasses import dataclass
from math import isfinite


def clamp(value: float) -> float:

    value = float(value)

    if not isfinite(value):
        raise ValueError("Non-finite evidence")

    return max(0.0, min(1.0, value))


@dataclass(frozen=True)
class FusionConfig:

    memory_weight: float = 0.80
    embedding_weight: float = 0.45

    threshold: float = 0.60
    margin: float = 0.08

    # Embedding alone cannot create a proposal.
    require_non_embedding_evidence: bool = True

    def __post_init__(self):

        for value in (
            self.memory_weight,
            self.embedding_weight,
            self.threshold,
            self.margin,
        ):
            if not isfinite(value) or not 0 <= value <= 1:
                raise ValueError(
                    "Invalid fusion configuration"
                )

        if self.threshold == 0:
            raise ValueError(
                "Threshold must be positive"
            )


@dataclass(frozen=True)
class FusionResult:

    score: float
    eligible: bool
    evidence: dict[str, float]


class HybridFusionEngine:

    def __init__(
        self,
        config: FusionConfig | None = None,
    ):
        self.config = config or FusionConfig()

    def fuse(
        self,
        *,
        base_score: float,
        lexical_score: float = 0.0,
        semantic_score: float = 0.0,
        memory_score: float = 0.0,
        embedding_score: float = 0.0,
        violations=(),
    ) -> FusionResult:

        base = clamp(base_score)
        lexical = clamp(lexical_score)
        semantic = clamp(semantic_score)
        memory = clamp(memory_score)
        embedding = clamp(embedding_score)

        score = 1.0 - (
            (1.0 - base)
            * (
                1.0
                - self.config.memory_weight * memory
            )
            * (
                1.0
                - self.config.embedding_weight
                * embedding
            )
        )

        if violations:
            score = 0.0

        independent_evidence = (
            lexical > 0
            or semantic > 0
            or memory > 0
        )

        eligible = (
            not violations
            and score >= self.config.threshold
            and (
                independent_evidence
                or not self.config
                .require_non_embedding_evidence
            )
        )

        return FusionResult(
            score=clamp(score),
            eligible=eligible,
            evidence={
                "base_score": base,
                "lexical": lexical,
                "semantic": semantic,
                "memory": memory,
                "embedding": embedding,
                "fused_score": clamp(score),
                "decision_eligible": float(eligible),
            },
        )
