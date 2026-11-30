import pytest
import pyarrow as pa
from odge.governance_ir.dag_v2 import GovernanceDAG
from odge.orchestrator.review_gate_v2 import record_approval
from odge.runtime.executor_v2 import execute_v2
from odge.runtime.lineage import table_digest

def fixture():
    table=pa.table({"value":[" 12 ","bad",None,"1.5"]})
    dag=GovernanceDAG.model_validate(dict(project_id="p",snapshot_id="s",input_hash=table_digest(table),
        ontology_id="medical",ontology_version="1",policy_version="1",nodes=[
        dict(node_id="a",concept_id="c",review_id="r",operator=dict(kind="NORMALIZE",field_id="f")),
        dict(node_id="b",concept_id="c",review_id="r",depends_on=["a"],operator=dict(kind="CAST",field_id="f",target="integer")),
        dict(node_id="c",concept_id="c",review_id="r",depends_on=["b"],operator=dict(kind="VALIDATE",field_id="f",check="not_null"))]))
    types={"f":"string"}
    columns={"f":"value"}
    approval=record_approval(dag,types,columns,"reviewer")
    return dag,types,columns,table,approval

def test_execution():
    dag,types,columns,table,approval=fixture()
    result=execute_v2(dag,types,columns,table,trusted_approval=approval,trusted_project_id="p",trusted_snapshot_id="s")
    assert result.processed["value"].to_pylist()==[12]
    assert result.quarantine["value"].to_pylist()==["bad",None,"1.5"]
    assert table["value"].to_pylist()==[" 12 ","bad",None,"1.5"]

def test_missing_approval():
    dag,types,columns,table,_=fixture()
    with pytest.raises(ValueError,match="Approval"):
        execute_v2(dag,types,columns,table,trusted_approval=None,trusted_project_id="p",trusted_snapshot_id="s")

def test_changed_input():
    dag,types,columns,table,approval=fixture()
    with pytest.raises(ValueError,match="content"):
        execute_v2(dag,types,columns,pa.table({"value":["13"]}),trusted_approval=approval,trusted_project_id="p",trusted_snapshot_id="s")

def test_wrong_scope():
    dag,types,columns,table,approval=fixture()
    with pytest.raises(ValueError,match="scope"):
        execute_v2(dag,types,columns,table,trusted_approval=approval,trusted_project_id="other",trusted_snapshot_id="s")
