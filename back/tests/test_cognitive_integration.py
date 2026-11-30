from types import SimpleNamespace
from odge.ontology.concepts import OntologySnapshot
from odge.semantic.document_v2 import FieldDocument
from odge.engine.cognitive_engine import CognitiveEngine
from odge.retrieval.hybrid_pipeline import RankedConcept, ConceptDocument
from infrastructure.vectorstore.qdrant_hybrid import IndexScope
from odge.retrieval.index_manager import IndexManager
from infrastructure.model_gateway.cache import ModelCache
import pytest

def scope():
    return IndexScope(project_id="p", ontology_id="medical", ontology_version="1", index_revision="r1")

def test_cognitive_pipeline():
    snapshot = OntologySnapshot.model_validate({"ontology_id":"medical","version":"1","concepts":[
        {"concept_id":"patient","label":"患者编号","semantic_type":"person_identifier","physical_types":["string"]}]})
    field = FieldDocument(field_id="f1", name="PAT_NO", physical_type="string", initial_semantic="unknown")
    hit = RankedConcept(concept_id="patient", document="患者编号", retrieval_score=.03,
        retrieval_rank=1, reranker_score=.9, final_rank=1, evidence=[{"channel":"dense","rank":1,"score":.9}])
    gateway = SimpleNamespace(reason_semantic=lambda *args: {"semantic_type":"person_identifier","concept_id":"patient","uncertainty":"low"})
    pipeline = SimpleNamespace(gateway=gateway, retrieve=lambda *args: [hit])
    result = CognitiveEngine(pipeline).inspect(scope=scope(), snapshot=snapshot, snapshot_id="s", field=field)
    assert result.decision.concept_id == "patient"
    assert result.decision.review_required

def test_manifest(tmp_path):
    manager = IndexManager(tmp_path)
    docs = [ConceptDocument(concept_id="a", document="test")]
    manager.publish(scope(), {"model":"test"}, docs)
    assert IndexManager(tmp_path).load(scope(), {"model":"test"}) == [docs[0].model_dump()]
    with pytest.raises(ValueError):
        manager.load(scope(), {"model":"different"})
    with pytest.raises(ValueError):
        manager.publish(scope(), {"model":"test"}, docs)

def test_cache(tmp_path):
    cache = ModelCache(tmp_path / "cache.db", max_entries=2)
    key = cache.key("p","m","embed",["synthetic"])
    assert cache.get(key) is None
    cache.put(key, {"value":[1]})
    assert ModelCache(tmp_path / "cache.db").get(key) == {"value":[1]}
    assert cache.key("other","m","embed",["synthetic"]) != key
