"""Execute approved GIR on a bounded Arrow snapshot; never mutate the input."""
import pyarrow as pa
from odge.governance_ir.plan import GovernancePlan
from odge.orchestrator.review_gate import Approval, require_approval
from odge.compiler.duckdb_compiler import DuckDBCompiler, quote_identifier
from odge.quality.validator import rejected_rows
from .models import ExecutionResult, RuleOutcome
from .operators import validate_operator_types
from .sandbox import isolated_connection
from .rollback import transaction
from .lineage import table_digest
from .checkpoint import Checkpoint

def execute(plan: GovernancePlan, schema: dict[str, str], table: pa.Table, *,
            trusted_approval: Approval | None, trusted_snapshot_id: str,
            trusted_input_hash: str) -> ExecutionResult:
    require_approval(plan, schema, trusted_approval)
    if plan.input_snapshot != trusted_snapshot_id:
        raise ValueError("Snapshot ID mismatch")
    if table.num_rows > 100_000 or table.nbytes > 128 * 1024**2:
        raise ValueError("Input exceeds runtime budget")
    names = table.column_names
    if len({n.casefold() for n in names}) != len(names) or "__odge_row_id" in {n.casefold() for n in names}:
        raise ValueError("Duplicate or reserved column")
    if not set(schema.values()) <= set(names) or len(set(schema.values())) != len(schema):
        raise ValueError("Input schema mismatch")
    digest = table_digest(table)
    if digest != trusted_input_hash:
        raise ValueError("Snapshot content mismatch")
    validate_operator_types(plan, table)
    compiled = DuckDBCompiler().compile(plan, schema)
    checkpoint = Checkpoint(digest, compiled.plan_hash)
    outcomes = []
    with isolated_connection() as conn:
        conn.register("incoming", table.append_column("__odge_row_id", pa.array(range(table.num_rows), type=pa.int64())))
        with transaction(conn):
            conn.execute("CREATE TEMP TABLE work AS SELECT * FROM incoming")
            for rule in compiled.rules:
                cursor = conn.execute(rule.sql)
                if rule.validation:
                    outcomes.append(RuleOutcome(rule.rule_id, tuple(row[0] for row in cursor.fetchall())))
                checkpoint = Checkpoint(digest, compiled.plan_hash, checkpoint.completed_rules + 1)
            columns = ", ".join(quote_identifier(n) for n in names)
            transformed = conn.execute(f'SELECT {columns} FROM work ORDER BY "__odge_row_id"').fetch_arrow_table()
    failures = rejected_rows(tuple(outcomes), table.num_rows)
    bad = set(failures)
    processed = transformed.take(pa.array([i for i in range(table.num_rows) if i not in bad], type=pa.int64()))
    quarantine = table.take(pa.array(failures, type=pa.int64()))
    return ExecutionResult(processed, quarantine, tuple(outcomes), compiled.plan_hash, digest, table_digest(processed))
