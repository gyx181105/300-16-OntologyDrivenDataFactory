"""审批摘要绑定物理列名；仅接受可信服务加载的审批记录。"""
import hashlib
import json
from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, Field
from odge.governance_ir.compiler_v2 import compile_dag

class ApprovalV2(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    execution_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    reviewer_id: str = Field(min_length=1)
    approved_at: datetime

def execution_hash(dag, field_types, columns):
    if set(field_types) != set(columns) or len(set(columns.values())) != len(columns):
        raise ValueError("Invalid column binding")
    compiled = compile_dag(dag, field_types)
    payload = json.dumps([compiled.plan_hash, columns, "duckdb-v2.0.0"], sort_keys=True, separators=(",",":"))
    return hashlib.sha256(payload.encode()).hexdigest()

def record_approval(dag, field_types, columns, reviewer_id):
    # 调用方负责认证、授权、审核记录真实性及持久化。
    if not dag.policy_version or any(not n.review_id for n in dag.nodes):
        raise ValueError("Missing reviewed policy provenance")
    return ApprovalV2(execution_hash=execution_hash(dag,field_types,columns),
        reviewer_id=reviewer_id,approved_at=datetime.now(timezone.utc))

def require_approval(dag, field_types, columns, approval):
    if not dag.policy_version or any(not n.review_id for n in dag.nodes):
        raise ValueError("Missing reviewed policy provenance")
    digest = execution_hash(dag,field_types,columns)
    if not isinstance(approval,ApprovalV2) or approval.execution_hash != digest:
        raise ValueError("Approval mismatch")
    return digest
