import pytest
import pyarrow as pa
from odge.ontology.concepts import Concept, OntologySnapshot
from odge.semantic.type_system import SemanticType
from odge.planner.models import FieldPolicy
from odge.orchestrator.workflow import prepare, run_prepared
from odge.orchestrator.review_gate import record_approval
from odge.orchestrator.state_machine import State, transition
from odge.evolution.feedback import capture_feedback
from odge.evolution.knowledge_reuse import reuse_hint
from odge.evolution.concept_discovery import discover
from odge.evolution.proposal import propose
from odge.evolution.training_export import export_labels
from infrastructure.kee.local_provider import LocalKnowledgeProvider

@pytest.fixture
def demo():
    snapshot = OntologySnapshot(ontology_id="demo", version="1", concepts=(
        Concept(concept_id="person.name", label="姓名", aliases=("XM",),
                semantic_type=SemanticType.PERSON_NAME, physical_types={"string"}),))
    table = pa.table({"XM": [" Alice ", " ", None, "Bob"], "Z003": ["a", "b", "c", "d"]})
    prepared = prepare(table, snapshot, {"f0": FieldPolicy(trim=True, required=True)},
        source_id="s1", table_id="t1", snapshot_id="snap1", plan_id="p1", mapping_revision="r1")
    return snapshot, table, prepared

def test_end_to_end(demo):
    _, table, prepared = demo
    approval = record_approval(prepared.plan, {"f0": "XM", "f1": "Z003"},
                               authenticated_reviewer_id="reviewer")
    state, result = run_prepared(prepared, table, trusted_approval=approval,
        trusted_snapshot_id="snap1", trusted_input_hash=prepared.input_hash)
    assert state == State.VALIDATED
    assert result.processed["XM"].to_pylist() == ["Alice", "Bob"]
    assert result.quarantine.num_rows == 2

def test_no_approval(demo):
    _, table, prepared = demo
    with pytest.raises(PermissionError):
        run_prepared(prepared, table, trusted_approval=None,
            trusted_snapshot_id="snap1", trusted_input_hash=prepared.input_hash)

def feedback(demo, decision="accept", concept_id="person.name"):
    snapshot, _, prepared = demo
    return capture_feedback(prepared.fields[0], snapshot, feedback_id=decision,
        project_id="project", authenticated_reviewer_id="reviewer",
        decision=decision, concept_id=concept_id)

def test_reuse_scope(demo):
    snapshot, _, _ = demo
    kwargs = dict(source_id="s1", table_id="t1", field_name="XM", physical_type="string")
    records = [feedback(demo)]
    assert reuse_hint(records, snapshot, project_id="project", **kwargs) == "person.name"
    assert reuse_hint(records, snapshot, project_id="other", **kwargs) is None
    records.append(feedback(demo, "reject", None))
    assert reuse_hint(records, snapshot, project_id="project", **kwargs) is None

def test_discovery(demo):
    _, _, prepared = demo
    proposals = propose(discover(list(prepared.fields)), ontology_id="demo", ontology_version="1")
    assert len(proposals) == 1
    assert proposals[0].normalized_name == "z003"
    assert proposals[0].status == "pending_review"

def test_export(demo):
    records = [feedback(demo)]
    assert export_labels(records, project_id="project", allowed_field_names=frozenset()) == []
    labels = export_labels(records, project_id="project", allowed_field_names=frozenset({"XM"}))
    assert labels[0]["concept_id"] == "person.name"
    assert "reviewer_id" not in labels[0]

def test_provider(demo):
    snapshot, _, _ = demo
    provider = LocalKnowledgeProvider([snapshot])
    copy = provider.get_snapshot("demo", "1")
    copy.concepts[0].label = "changed"
    assert provider.get_snapshot("demo", "1").concepts[0].label == "姓名"
    with pytest.raises(KeyError):
        provider.get_snapshot("demo", "2")

def test_invalid_transition():
    with pytest.raises(ValueError):
        transition(State.CREATED, State.RUNNING)

def test_feedback_wrong_concept(demo):
    with pytest.raises(ValueError):
        feedback(demo, concept_id="other")
