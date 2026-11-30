"""Explainable ranking results; scores are not calibrated probabilities."""
from pydantic import BaseModel, Field
from .dimensions import SemanticDescriptor
from .type_system import SemanticType, USTS_VERSION

class SemanticCandidate(BaseModel):
    kind: SemanticType
    score: float = Field(ge=0, le=1)
    evidence: dict[str, float] = Field(default_factory=dict)

class SemanticResult(BaseModel):
    ordinal: int
    name: str
    kind: SemanticType
    candidates: list[SemanticCandidate]
    review_required: bool
    reason: str
    type_system_version: str = USTS_VERSION

    descriptor: SemanticDescriptor | None = None
