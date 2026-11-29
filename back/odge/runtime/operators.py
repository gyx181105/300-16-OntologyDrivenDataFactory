"""Check actual Arrow schema before compiling any operation."""
import pyarrow as pa
from odge.governance_ir.plan import GovernancePlan

def validate_operator_types(plan: GovernancePlan, table: pa.Table) -> None:
    for rule in plan.rules:
        op = rule.operator
        dtype = table.schema.field(op.field).type
        if op.op == "NORMALIZE" or (op.op == "VALIDATE" and op.check == "non_blank"):
            if not (pa.types.is_string(dtype) or pa.types.is_large_string(dtype)):
                raise ValueError("String operator requires string column")
