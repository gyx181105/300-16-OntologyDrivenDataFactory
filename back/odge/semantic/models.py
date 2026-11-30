"""Explainable ranking results; scores are not calibrated probabilities."""
from typing import Literal
from pydantic import BaseModel, Field
from .dimensions import SemanticDescriptor
from .type_system import SemanticType, USTS_VERSION

class SemanticCandidate(BaseModel):
    kind: SemanticType
    score: float = Field(ge=0, le=1)
    evidence: dict[str, float] = Field(default_factory=dict)

class SemanticUncertainty(BaseModel):
    """诊断分数而非概率；缺失候选时不虚构分差。"""
    status: Literal["resolved","ambiguous","conflicted","unknown"]
    reason: str
    candidate_count: int = Field(ge=0)
    top_score: float | None = None
    score_gap: float | None = None
    conflicts: list[str] = Field(default_factory=list)

class SemanticResult(BaseModel):
    ordinal: int
    name: str
    kind: SemanticType
    candidates: list[SemanticCandidate]
    review_required: bool
    reason: str
    type_system_version: str = USTS_VERSION

    descriptor: SemanticDescriptor | None = None
    uncertainty: SemanticUncertainty | None = None
