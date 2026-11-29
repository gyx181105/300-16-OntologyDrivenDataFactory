"""Only fixed SQL templates; identifiers are quoted, never interpolated raw."""
from odge.governance_ir.plan import GovernancePlan, plan_digest
from odge.governance_ir.validator import validate_plan
from .models import CompiledPlan, CompiledRule

def quote_identifier(name: str) -> str:
    if not name or "\x00" in name:
        raise ValueError("Invalid identifier")
    return '"' + name.replace('"', '""') + '"'

class DuckDBCompiler:
    def compile(self, plan: GovernancePlan, schema: dict[str, str]) -> CompiledPlan:
        validate_plan(plan, schema)
        rules = []
        for rule in plan.rules:
            op = rule.operator
            col = quote_identifier(op.field)
            if op.op == "NORMALIZE":
                sql = f"UPDATE work SET {col} = trim({col}) WHERE {col} IS NOT NULL"
                rules.append(CompiledRule(rule.rule_id, sql, False))
            elif op.op == "VALIDATE":
                predicate = f"{col} IS NULL"
                if op.check == "non_blank":
                    predicate += f" OR trim({col}) = ''"
                sql = f'SELECT "__odge_row_id" FROM work WHERE {predicate} ORDER BY 1'
                rules.append(CompiledRule(rule.rule_id, sql, True))
            else:
                raise ValueError("Unsupported operator")
        return CompiledPlan(plan_digest(plan), tuple(rules))
