import pytest
from odge.ontology.concepts import OntologySnapshot
from odge.governance_ir.ontology_rules_v2 import PolicySnapshot, ConceptPolicy
from odge.governance_ir.rule_compiler_v2 import ReviewedBinding, compile_rules

def inputs():
    ontology = OntologySnapshot.model_validate(dict(ontology_id="medical",version="1",concepts=[
        dict(concept_id="patient",label="患者编号",semantic_type="person_identifier",physical_types=["string"])]))
    policies = PolicySnapshot(ontology_id="medical",ontology_version="1",policy_version="p1",
        policies=(ConceptPolicy(concept_id="patient",normalize="trim",required=True,redact=True),))
    binding = ReviewedBinding(project_id="p",snapshot_id="s",ontology_id="medical",ontology_version="1",
        field_id="f1",concept_id="patient",review_id="r1")
    return dict(project_id="p",snapshot_id="s",input_hash="a"*64,ontology=ontology,
        policies=policies,bindings=[binding],field_types={"f1":"string"})

def test_rule_compile():
    dag, compiled = compile_rules(**inputs())
    assert [n.operator.kind for n in compiled.nodes] == ["NORMALIZE","VALIDATE","MASK"]
    assert all(n.review_id=="r1" for n in dag.nodes)
    assert dag.policy_version=="p1"
    assert compiled.review_required

def test_wrong_scope():
    args=inputs()
    args["project_id"]="other"
    with pytest.raises(ValueError,match="scope"):
        compile_rules(**args)

def test_no_review():
    args=inputs()
    args["bindings"]=[]
    with pytest.raises(ValueError):
        compile_rules(**args)

def test_policy_version_digest():
    args=inputs()
    _, a=compile_rules(**args)
    args["policies"]=args["policies"].model_copy(update={"policy_version":"p2"})
    _, b=compile_rules(**args)
    assert a.plan_hash != b.plan_hash

def test_catalog_physical_mismatch_uses_table_type():
    """概念目录写 integer、表字段是 string 时，审核后仍可编译。"""
    ontology = OntologySnapshot.model_validate(dict(
        ontology_id="medical", version="1",
        concepts=[dict(
            concept_id="surgery_duration", label="手术时长",
            semantic_type="quantity", physical_types=["integer"],
        )],
    ))
    policies = PolicySnapshot(
        ontology_id="medical", ontology_version="1", policy_version="p1",
        policies=(ConceptPolicy(concept_id="surgery_duration", normalize="trim"),),
    )
    binding = ReviewedBinding(
        project_id="p", snapshot_id="s", ontology_id="medical", ontology_version="1",
        field_id="f136", concept_id="surgery_duration", review_id="r1",
    )
    dag, compiled = compile_rules(
        project_id="p", snapshot_id="s", input_hash="a" * 64,
        ontology=ontology, policies=policies, bindings=[binding],
        field_types={"f136": "string"},
    )
    assert [n.operator.kind for n in compiled.nodes] == ["NORMALIZE"]
    assert dag.nodes[0].review_id == "r1"
