"""不可变治理 DAG，绑定项目、输入摘要和本体版本。"""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from .operators_v2 import OperatorV2

class GovernanceNode(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    node_id: str = Field(min_length=1)
    concept_id: str = Field(min_length=1)
    depends_on: tuple[str, ...] = ()
    review_id: str | None = Field(default=None, min_length=1)
    operator: OperatorV2

class GovernanceDAG(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    schema_version: Literal["2.0.0"] = "2.0.0"
    project_id: str = Field(min_length=1)
    snapshot_id: str = Field(min_length=1)
    input_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    ontology_id: str = Field(min_length=1)
    ontology_version: str = Field(min_length=1)
    policy_version: str | None = Field(default=None, min_length=1)
    nodes: tuple[GovernanceNode, ...] = Field(min_length=1, max_length=100000)
