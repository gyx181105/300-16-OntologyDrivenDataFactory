"""不依赖模型服务的跨模块回归测试。"""
from types import SimpleNamespace
from unittest.mock import Mock
from odge.semantic.classifier import SemanticClassifier
from odge.semantic.document_v2 import FieldDocument
from odge.profiling.profiler import profile_fields
from odge.ontology.concepts import OntologySnapshot
from odge.engine.cognitive_engine import CognitiveEngine
from odge.sir.models_v2 import SemanticFieldV2
from odge.context.graph import FieldContextGraph, FieldEdge
from odge.context.features import context_features
from odge.evaluation.production import summarize

def inspect(name, values):
    profile=profile_fields([name],[[v] for v in values]).fields[0]
    recognition=SemanticClassifier().recognize(profile)
    field=FieldDocument(field_id="f0",name=name,physical_type=profile.inferred_type,
                        initial_semantic=recognition.kind)
    snapshot=OntologySnapshot(ontology_id="test",version="1",concepts=())
    scope=SimpleNamespace(project_id="p",ontology_id="test",ontology_version="1")
    pipeline=Mock()
    pipeline.retrieve.return_value=[]
    result=CognitiveEngine(pipeline).inspect(scope=scope,snapshot=snapshot,
        snapshot_id="d",field=field,semantic_recognition=recognition,
        reasoning_enabled=False)
    return recognition,result,pipeline

def test_conflict_veto_and_roundtrip():
    recognition,result,pipeline=inspect("birth_date",["2023-02-29"]*3)
    assert recognition.uncertainty.status=="conflicted"
    assert result.decision.status=="unmapped"
    assert result.decision.reason=="usts_conflicting_evidence"
    assert result.decision.review_required
    pipeline.retrieve.assert_not_called()
    assert SemanticFieldV2.model_validate_json(result.model_dump_json())==result

def test_legacy_sir_and_normal_retrieval():
    recognition,result,pipeline=inspect("patient_id",["P001","P002","P003"])
    assert recognition.uncertainty.status=="resolved"
    pipeline.retrieve.assert_called_once()
    old=result.model_dump(exclude={"semantic_recognition"})
    assert SemanticFieldV2.model_validate(old).semantic_recognition is None

def test_context_excludes_conflict():
    recognition,_,_=inspect("birth_date",["2023-02-29"]*3)
    graph=FieldContextGraph(nodes=[],edges=[FieldEdge(source=0,target=1,
        relation="same_normalized_name",weight=1)])
    assert context_features(graph,{0:recognition})=={}

def test_production_status_not_accuracy():
    _,result,_=inspect("birth_date",["2023-02-29"]*3)
    item={"name":"birth_date","sir":result.model_dump(mode="json")}
    old={"name":"old","sir":{**item["sir"],"field_id":"f1"}}
    old["sir"].pop("semantic_recognition")
    report=summarize(2,[("batch",[item,old])])
    assert report["semantic_status_counts"]=={"conflicted":1,"unrecorded":1}
    assert report["semantic_accuracy"] is None
    assert report["reviewed_fields"]==0
