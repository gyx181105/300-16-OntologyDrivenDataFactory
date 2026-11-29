import pytest
import pyarrow as pa
from odge.governance_ir.models import GovernanceRule
from odge.governance_ir.operators import Normalize, Validate
from odge.governance_ir.plan import GovernancePlan
from odge.orchestrator.review_gate import record_approval
from odge.runtime.executor import execute
from odge.runtime.lineage import table_digest
from odge.runtime.sandbox import isolated_connection
from odge.runtime.rollback import transaction
from odge.quality.report import build_report

@pytest.fixture
def inputs():
    table = pa.table({"XM": [" Alice ", " ", None, "Bob"]})
    schema = {"f1": "XM"}
    rules = tuple(GovernanceRule(rule_id=str(i), field_id="f1", concept_id="person.name",
        operator=op, reason="Explicit policy") for i, op in enumerate(
        [Normalize(field="XM"), Validate(field="XM", check="non_blank")]))
    plan = GovernancePlan(plan_id="p1", input_snapshot="snap1", ontology_id="demo",
        ontology_version="1", mapping_revision="r1", source_id="s1", table_id="t1", rules=rules)
    approval = record_approval(plan, schema, authenticated_reviewer_id="reviewer")
    return plan, schema, table, approval

def run(inputs, **overrides):
    plan, schema, table, approval = inputs
    kwargs = dict(trusted_approval=approval, trusted_snapshot_id="snap1",
                  trusted_input_hash=table_digest(table))
    kwargs.update(overrides)
    return execute(plan, schema, table, **kwargs)

def test_execution(inputs):
    result = run(inputs)
    assert result.processed["XM"].to_pylist() == ["Alice", "Bob"]
    assert result.quarantine["XM"].to_pylist() == [" ", None]
    assert inputs[2]["XM"].to_pylist() == [" Alice ", " ", None, "Bob"]
    assert build_report(result).pass_ratio == .5

def test_repeatability(inputs):
    assert run(inputs).output_hash == run(inputs).output_hash

def test_missing_approval(inputs):
    with pytest.raises(PermissionError):
        run(inputs, trusted_approval=None)

def test_wrong_snapshot(inputs):
    with pytest.raises(ValueError, match="Snapshot ID"):
        run(inputs, trusted_snapshot_id="other")

def test_wrong_hash(inputs):
    with pytest.raises(ValueError, match="content mismatch"):
        run(inputs, trusted_input_hash="0"*64)

def test_wrong_type(inputs):
    plan, schema, _, approval = inputs
    with pytest.raises(ValueError, match="String operator"):
        run((plan, schema, pa.table({"XM": [1, 2]}), approval))

def test_rollback():
    with isolated_connection() as conn:
        conn.execute("CREATE TABLE t (v INTEGER)")
        with pytest.raises(RuntimeError):
            with transaction(conn):
                conn.execute("INSERT INTO t VALUES (1)")
                raise RuntimeError("synthetic failure")
        assert conn.execute("SELECT count(*) FROM t").fetchone()[0] == 0

def test_quoted_identifier():
    from odge.compiler.duckdb_compiler import quote_identifier
    assert quote_identifier('a"b') == '"a""b"'
