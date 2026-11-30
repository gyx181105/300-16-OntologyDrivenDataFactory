import pytest
from odge.governance_ir.dag_v2 import GovernanceDAG
from odge.governance_ir.compiler_v2 import compile_dag

def plan(nodes):
    return GovernanceDAG.model_validate(dict(project_id="p",snapshot_id="s",input_hash="a"*64,
        ontology_id="medical",ontology_version="1",nodes=nodes))

def node(key,kind,depends=(),**kwargs):
    return dict(node_id=key,concept_id="patient",depends_on=depends,
        operator=dict(kind=kind,field_id="f1",**kwargs))

def test_compile():
    dag=plan([node("b","VALIDATE",("a",),check="non_blank"),node("a","NORMALIZE")])
    result=compile_dag(dag,{"f1":"string"})
    assert [n.node_id for n in result.nodes]==["a","b"]
    assert result.review_required
    assert result.plan_hash==compile_dag(dag,{"f1":"string"}).plan_hash

def test_cycle():
    with pytest.raises(ValueError):
        compile_dag(plan([node("a","NORMALIZE",("b",)),node("b","NORMALIZE",("a",))]),{"f1":"string"})

def test_type():
    with pytest.raises(ValueError):
        compile_dag(plan([node("a","NORMALIZE")]),{"f1":"integer"})

def test_unordered_field():
    with pytest.raises(ValueError):
        compile_dag(plan([node("a","NORMALIZE"),node("b","MASK")]),{"f1":"string"})
