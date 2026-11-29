"""Knowledge proposals are review-only and cannot mutate ontology."""
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

class KnowledgeProposal(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    ontology_id: str
    ontology_version: str
    normalized_name: str = Field(min_length=1)
    physical_type: str
    evidence_field_ids: tuple[str, ...] = Field(min_length=1)
    status: Literal["pending_review"] = "pending_review"

def propose(groups, *, ontology_id: str, ontology_version: str):
    return tuple(KnowledgeProposal(ontology_id=ontology_id, ontology_version=ontology_version,
        normalized_name=name, physical_type=kind, evidence_field_ids=ids)
        for (name, kind), ids in sorted(groups.items()))
