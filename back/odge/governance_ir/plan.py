"""Versioned plan and canonical content fingerprint."""
import hashlib
import json
from pydantic import BaseModel, ConfigDict, Field
from .models import GovernanceRule

class GovernancePlan(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    schema_version: str = "0.1.0"
    plan_id: str = Field(min_length=1)
    version: int = Field(default=1, ge=1)
    input_snapshot: str = Field(min_length=1)
    ontology_id: str = Field(min_length=1)
    ontology_version: str = Field(min_length=1)
    mapping_revision: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    table_id: str = Field(min_length=1)
    rules: tuple[GovernanceRule, ...] = Field(min_length=1)

def plan_digest(plan: GovernancePlan) -> str:
    payload = json.dumps(plan.model_dump(mode="json"), sort_keys=True,
                         ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
