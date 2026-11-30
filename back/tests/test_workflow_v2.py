import pytest
import pyarrow as pa
from odge.ontology.concepts import OntologySnapshot
from odge.governance_ir.ontology_rules_v2 import PolicySnapshot,ConceptPolicy
from odge.governance_ir.rule_compiler_v2 import ReviewedBinding
from odge.orchestrator.workflow_v2 import prepare_v2,run_v2
from odge.orchestrator.review_gate_v2 import record_approval
from odge.quality.report_v2 import quality_report
from odge.runtime.models import ExecutionResult

def prepare():
    table=pa.table({"PAT_NO":[" A "," ",None]})
    ontology=OntologySnapshot.model_validate(dict(ontology_id="medical",version="1",concepts=[
        dict(concept_id="patient",label="患者编号",semantic_type="person_identifier",physical_types=["string"])]))
    policies=PolicySnapshot(ontology_id="medical",ontology_version="1",policy_version="p1",
        policies=(ConceptPolicy(concept_id="patient",normalize="trim",required=True,redact=True),))
    binding=ReviewedBinding(project_id="p",snapshot_id="s",ontology_id="medical",ontology_version="1",
        field_id="f1",concept_id="patient",review_id="r1")
    prepared=prepare_v2(project_id="p",snapshot_id="s",table=table,ontology=ontology,
        policies=policies,bindings=[binding],columns={"f1":"PAT_NO"})
    return table,prepared

def test_workflow():
    table,p=prepare()
    approval=record_approval(p.dag,dict(p.field_types),dict(p.columns),"reviewer")
    completed=run_v2(p,table,trusted_approval=approval,trusted_project_id="p",trusted_snapshot_id="s")
    assert completed.result.processed["PAT_NO"].to_pylist()==["[REDACTED]"]
    assert completed.result.quarantine["PAT_NO"].to_pylist()==[" ",None]
    assert completed.quality["pass_ratio"]==pytest.approx(1/3)
    assert completed.lineage["nodes"][0]["review_id"]=="r1"
    assert completed.lineage["execution_hash"]==p.execution_hash

def test_no_approval():
    table,p=prepare()
    with pytest.raises(ValueError,match="Approval"):
        run_v2(p,table,trusted_approval=None,trusted_project_id="p",trusted_snapshot_id="s")

def test_empty_quality():
    table=pa.table({"value":pa.array([],type=pa.string())})
    report=quality_report(ExecutionResult(table,table,(),"p","i","o"))
    assert report["pass_ratio"] is None
