"""Conservative plan risk derived from the operator registry."""
from odge.governance_ir.plan import GovernancePlan
from odge.governance_ir.registry import operator_risk

def assess_risk(plan: GovernancePlan) -> str:
    order = {"low": 0, "medium": 1, "high": 2}
    return max((operator_risk(r.operator.op) for r in plan.rules), key=order.__getitem__)
