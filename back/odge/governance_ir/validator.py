"""Structural and schema binding checks before approval."""
from .plan import GovernancePlan
from .registry import operator_risk

def validate_plan(plan: GovernancePlan, schema: dict[str, str]) -> None:
    plan = GovernancePlan.model_validate_json(plan.model_dump_json())
    if plan.schema_version != "0.1.0":
        raise ValueError("Unsupported GIR version")
    seen = set()
    for rule in plan.rules:
        if rule.rule_id in seen:
            raise ValueError("Duplicate rule ID")
        seen.add(rule.rule_id)
        operator_risk(rule.operator.op)
        if schema.get(rule.field_id) != rule.operator.field:
            raise ValueError("Field binding mismatch")
