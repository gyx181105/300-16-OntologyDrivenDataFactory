"""Historical semantic recognition payload kept for SIR/JSON compatibility.

New production paths do not run a rule classifier. Prefer LLM ontology drafts
and reviewed mappings. SemanticResult remains so older persisted payloads can
still be loaded.
"""
from typing import Literal

from pydantic import BaseModel, Field

from .dimensions import SemanticDescriptor
from .type_system import SemanticType


class SemanticCandidate(BaseModel):
    kind: SemanticType
    score: float = Field(ge=0, le=1)
    evidence: dict[str, float] = Field(default_factory=dict)


class SemanticUncertainty(BaseModel):
    """Diagnostic scores, not calibrated probabilities."""
    status: Literal["resolved", "ambiguous", "conflicted", "unknown"]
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
    type_system_version: str = "metadata-only"
    descriptor: SemanticDescriptor | None = None
    uncertainty: SemanticUncertainty | None = None


def metadata_only_semantic(ordinal: int, name: str) -> SemanticResult:
    """Stub used by legacy lexical alignment when no reviewed LLM mapping exists."""
    return SemanticResult(
        ordinal=ordinal,
        name=name,
        kind=SemanticType.UNKNOWN,
        candidates=[],
        review_required=True,
        reason="legacy_metadata_only",
        type_system_version="metadata-only",
    )
