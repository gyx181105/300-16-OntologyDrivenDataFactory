"""Immutable GIR proposal. No executable code or SQL."""
from pydantic import BaseModel, ConfigDict, Field
from .operators import Operator

class GovernanceRule(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    rule_id: str = Field(min_length=1)
    field_id: str = Field(min_length=1)
    concept_id: str = Field(min_length=1)
    operator: Operator
    reason: str = Field(min_length=1)
