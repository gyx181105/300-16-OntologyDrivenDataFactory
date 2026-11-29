"""Reviewed metadata feedback; never store raw cell values."""
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from odge.profiling.models import PhysicalType

class Feedback(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    feedback_id: str = Field(min_length=1)
    project_id: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    table_id: str = Field(min_length=1)
    field_id: str = Field(min_length=1)
    field_name: str = Field(min_length=1)
    physical_type: PhysicalType
    ontology_id: str
    ontology_version: str
    snapshot_id: str
    reviewer_id: str = Field(min_length=1)
    reviewed_at: datetime
    decision: Literal["accept", "correct", "reject"]
    concept_id: str | None = None

    @model_validator(mode="after")
    def check_decision(self):
        if (self.decision == "reject") != (self.concept_id is None):
            raise ValueError("Invalid feedback decision")
        return self
