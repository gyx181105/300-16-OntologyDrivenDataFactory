"""SIR 2.0 实验协议：保留证据和决策，不直接进入 GIR 执行。"""
from pydantic import BaseModel, ConfigDict, Field
from odge.semantic.models import SemanticResult
from odge.evidence.contracts import Candidate, Decision

class SemanticFieldV2(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    schema_version: str = "2.0.0"
    field_id: str
    project_id: str
    snapshot_id: str
    ontology_id: str
    ontology_version: str
    physical_type: str
    semantic_type: str
    candidates: tuple[Candidate, ...]
    decision: Decision
    algorithm_version: str = "heae-2.0.0"

    semantic_recognition: SemanticResult | None = None
