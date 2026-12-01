import pyarrow as pa
from odge.governance_ir.dag_v2 import GovernanceDAG
from odge.orchestrator.review_gate_v2 import record_approval
from odge.runtime.executor_v2 import execute_v2
from odge.runtime.lineage import table_digest


def _run(nodes, table, columns, types):
    dag = GovernanceDAG.model_validate(
        dict(
            project_id="p",
            snapshot_id="s",
            input_hash=table_digest(table),
            ontology_id="medical",
            ontology_version="1",
            policy_version="1",
            nodes=nodes,
        )
    )
    approval = record_approval(dag, types, columns, "reviewer")
    return execute_v2(
        dag,
        types,
        columns,
        table,
        trusted_approval=approval,
        trusted_project_id="p",
        trusted_snapshot_id="s",
    )


def test_unique_keeps_first_quarantines_dupes():
    table = pa.table({"id": ["a", "b", "a", "c", "b"]})
    result = _run(
        [
            dict(
                node_id="u",
                concept_id="c",
                review_id="r",
                operator=dict(kind="UNIQUE", field_id="f"),
            )
        ],
        table,
        {"f": "id"},
        {"f": "string"},
    )
    assert result.processed["id"].to_pylist() == ["a", "b", "c"]
    assert result.quarantine["id"].to_pylist() == ["a", "b"]
    assert result.outcomes[0].failed_rows == (2, 4)


def test_accepted_values_quarantines_outsiders():
    table = pa.table({"sex": ["M", "X", "F", None, "M"]})
    result = _run(
        [
            dict(
                node_id="a",
                concept_id="c",
                review_id="r",
                operator=dict(
                    kind="ACCEPTED_VALUES",
                    field_id="f",
                    values=["M", "F"],
                ),
            )
        ],
        table,
        {"f": "sex"},
        {"f": "string"},
    )
    assert result.processed["sex"].to_pylist() == ["M", "F", None, "M"]
    assert result.quarantine["sex"].to_pylist() == ["X"]
