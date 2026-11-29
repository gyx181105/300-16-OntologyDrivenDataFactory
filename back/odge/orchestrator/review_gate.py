"""Approval integrity contract. Trusted reviewer identity must come from application auth."""
from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, Field
from odge.governance_ir.plan import GovernancePlan, plan_digest
from odge.governance_ir.validator import validate_plan

class Approval(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    plan_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    reviewer_id: str = Field(min_length=1)
    approved_at: datetime

def record_approval(plan: GovernancePlan, schema: dict[str, str], *,
                    authenticated_reviewer_id: str) -> Approval:
    """Internal service only; caller must authenticate and authorize reviewer."""
    validate_plan(plan, schema)
    if not authenticated_reviewer_id.strip():
        raise ValueError("Reviewer required")
    return Approval(plan_hash=plan_digest(plan), reviewer_id=authenticated_reviewer_id,
                    approved_at=datetime.now(timezone.utc))

def require_approval(plan: GovernancePlan, schema: dict[str, str],
                     trusted_approval: Approval | None) -> None:
    """Caller must load approval from trusted storage, never from client payload."""
    validate_plan(plan, schema)
    if trusted_approval is None or trusted_approval.plan_hash != plan_digest(plan):
        raise PermissionError("Matching approval required")
