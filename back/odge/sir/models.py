"""SIR proposal contract; proposals never authorize execution."""
from pydantic import BaseModel, Field
from odge.semantic.type_system import SemanticType
from .types import SIR_VERSION, MappingStatus
from .provenance import Provenance

class ConceptCandidate(BaseModel):
    concept_id: str = Field(min_length=1)
    score: float = Field(ge=0, le=1)
    evidence: dict[str, float]
    violations: list[str] = Field(default_factory=list)

class SemanticField(BaseModel):
    schema_version: str = SIR_VERSION
    field_id: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    table_id: str = Field(min_length=1)
    ordinal: int = Field(ge=0)
    physical_name: str
    physical_type: str
    semantic_type: SemanticType
    concept_candidates: list[ConceptCandidate]
    proposed_concept_id: str | None = None
    status: MappingStatus
    review_required: bool = True
    provenance: Provenance
