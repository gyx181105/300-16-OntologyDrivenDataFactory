import pytest
from pydantic import ValidationError, TypeAdapter
from odge.profiling.profiler import profile_fields
from odge.semantic.classifier import SemanticClassifier
from odge.semantic.type_system import SemanticType
from odge.ontology.concepts import Concept, OntologySnapshot
from odge.ontology.alignment import OntologyAligner
from odge.matching.retriever import ConceptRetriever
from odge.planner.models import FieldPolicy
from odge.planner.planner import build_plan
from odge.planner.risk_assessment import assess_risk
from odge.governance_ir.operators import Operator
from odge.governance_ir.plan import plan_digest
from odge.governance_ir.validator import validate_plan
from odge.orchestrator.review_gate import record_approval, require_approval

@pytest.fixture
def inputs():
    snapshot = OntologySnapshot(ontology_id="demo", version="1", concepts=(
        Concept(concept_id="person.name", label="姓名", aliases=("XM",),
                semantic_type=SemanticType.PERSON_NAME, physical_types={"string"}),))
    field = profile_fields(["XM"], [(" Synthetic ",)]).fields[0]
    sir = OntologyAligner(ConceptRetriever(snapshot)).align(
        field, SemanticClassifier().recognize(field), field_id="f1", source_id="s1",
        table_id="t1", snapshot_id="snap1", profile_ref="p1")
    return sir, snapshot

@pytest.fixture
def plan(inputs):
    sir, snapshot = inputs
    return build_plan([sir], snapshot, {"f1": FieldPolicy(trim=True, required=True)},
                      plan_id="p1", mapping_revision="r1")

def test_plan(plan):
    assert [r.operator.op for r in plan.rules] == ["NORMALIZE", "VALIDATE"]
    assert assess_risk(plan) == "medium"
    assert len(plan_digest(plan)) == 64

def test_approval(plan):
    schema = {"f1": "XM"}
    approval = record_approval(plan, schema, authenticated_reviewer_id="reviewer")
    require_approval(plan, schema, approval)

def test_missing_approval(plan):
    with pytest.raises(PermissionError):
        require_approval(plan, {"f1": "XM"}, None)

def test_changed_plan(plan):
    schema = {"f1": "XM"}
    approval = record_approval(plan, schema, authenticated_reviewer_id="reviewer")
    with pytest.raises(PermissionError):
        require_approval(plan.model_copy(update={"version": 2}), schema, approval)

def test_wrong_binding(plan):
    with pytest.raises(ValueError, match="binding"):
        validate_plan(plan, {"f1": "OTHER"})

def test_operator_allowlist():
    with pytest.raises(ValidationError):
        TypeAdapter(Operator).validate_python({"op": "SQL", "field": "XM"})

def test_no_implicit_rules(inputs):
    sir, snapshot = inputs
    with pytest.raises(ValidationError):
        build_plan([sir], snapshot, {}, plan_id="p1", mapping_revision="r1")

def test_unmapped_rejected(inputs):
    sir, snapshot = inputs
    from odge.sir.types import MappingStatus
    sir = sir.model_copy(update={"status": MappingStatus.UNMAPPED, "proposed_concept_id": None})
    with pytest.raises(ValueError, match="Mapping proposal"):
        build_plan([sir], snapshot, {"f1": FieldPolicy(trim=True)},
                   plan_id="p1", mapping_revision="r1")
