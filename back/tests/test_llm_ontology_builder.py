"""LLM ontology draft structure validation with a mock gateway."""
import pytest

from odge.ontology.llm_builder import (
    _drop_dangling_graph,
    _merge_drafts,
    generate_ontology,
)
from odge.ontology.semantic_asset import (
    DocumentExcerpt,
    FieldMeaning,
    OntologyContext,
    OntologyDraft,
    SemanticConcept,
    SemanticRelation,
    SemanticRule,
    SourceField,
    validate_draft,
)


def _context(*, with_doc: bool = False) -> OntologyContext:
    docs = (DocumentExcerpt(source_id="doc1", text="患者编号唯一标识"),) if with_doc else ()
    return OntologyContext(
        dataset_id="ds1",
        fields=(
            SourceField(field_id="f0", name="PAT_ID", physical_type="string", examples=("P001",)),
            SourceField(field_id="f1", name="XM", physical_type="string", examples=("张三",)),
        ),
        documents=docs,
    )


def _valid_raw() -> dict:
    return {
        "concepts": [
            {"concept_id": "person.id", "label": "患者编号", "description": "患者唯一标识"},
            {"concept_id": "person.name", "label": "姓名", "description": "患者姓名"},
        ],
        "mappings": [
            {
                "field_id": "f0",
                "business_name": "患者编号",
                "concept_id": "person.id",
                "description": "患者唯一标识",
                "source_ids": [],
            },
            {
                "field_id": "f1",
                "business_name": "姓名",
                "concept_id": "person.name",
                "description": "患者姓名",
                "source_ids": [],
            },
        ],
        "relations": [
            {
                "subject": "person.id",
                "predicate": "identifies",
                "object": "person.name",
                "source_ids": [],
            }
        ],
        "rules": [
            {
                "concept_id": "person.id",
                "description": "每位患者应有唯一编号",
                "source_ids": [],
            }
        ],
    }


class MockGateway:
    def __init__(self, payload):
        self.payload = payload
        self.calls = 0

    def reason_semantic(self, system_prompt, user_payload):
        self.calls += 1
        assert "field_id" in str(user_payload) or "fields" in user_payload
        if callable(self.payload):
            return self.payload(user_payload)
        return self.payload


def test_validate_draft_requires_full_field_coverage():
    context = _context()
    draft = OntologyDraft(
        concepts=(SemanticConcept(concept_id="c1", label="A", description="desc"),),
        mappings=(
            FieldMeaning(field_id="f0", concept_id="c1", description="ok"),
        ),
    )
    with pytest.raises(ValueError, match="exactly once"):
        validate_draft(context, draft)


def test_validate_draft_rejects_unknown_concept_reference():
    context = _context()
    draft = OntologyDraft(
        concepts=(SemanticConcept(concept_id="c1", label="A", description="desc"),),
        mappings=(
            FieldMeaning(field_id="f0", concept_id="missing", description="bad"),
            FieldMeaning(field_id="f1", concept_id=None, description="unknown"),
        ),
    )
    with pytest.raises(ValueError, match="Unknown mapped concept"):
        validate_draft(context, draft)


def test_validate_draft_rejects_unknown_relation_and_rule():
    context = _context()
    draft = OntologyDraft(
        concepts=(SemanticConcept(concept_id="c1", label="A", description="desc"),),
        mappings=(
            FieldMeaning(field_id="f0", concept_id="c1", description="ok"),
            FieldMeaning(field_id="f1", concept_id=None, description="unknown"),
        ),
        relations=(SemanticRelation(subject="c1", predicate="x", object="missing"),),
    )
    with pytest.raises(ValueError, match="Unknown relation endpoint"):
        validate_draft(context, draft)
    draft = OntologyDraft(
        concepts=draft.concepts,
        mappings=draft.mappings,
        rules=(SemanticRule(concept_id="missing", description="rule"),),
    )
    with pytest.raises(ValueError, match="Unknown rule concept"):
        validate_draft(context, draft)


def test_validate_draft_rejects_unknown_document_reference():
    context = _context(with_doc=True)
    draft = OntologyDraft(
        concepts=(SemanticConcept(concept_id="c1", label="A", description="desc"),),
        mappings=(
            FieldMeaning(
                field_id="f0",
                concept_id="c1",
                description="ok",
                source_ids=("ghost",),
            ),
            FieldMeaning(field_id="f1", concept_id=None, description="unknown"),
        ),
    )
    with pytest.raises(ValueError, match="Unknown document reference"):
        validate_draft(context, draft)


def test_generate_ontology_with_mock_provider():
    gateway = MockGateway(_valid_raw())
    draft = generate_ontology(_context(), "patients", gateway)
    assert gateway.calls == 1
    assert {m.field_id for m in draft.mappings} == {"f0", "f1"}
    assert {c.concept_id for c in draft.concepts} == {"person.id", "person.name"}
    assert draft.relations and draft.rules


def test_generate_ontology_rejects_empty_mappings():
    gateway = MockGateway({"concepts": [], "mappings": []})
    with pytest.raises(ValueError, match="empty field mappings"):
        generate_ontology(_context(), "patients", gateway)


def test_generate_ontology_rejects_non_object():
    gateway = MockGateway(["not", "an", "object"])
    with pytest.raises(ValueError, match="non-object"):
        generate_ontology(_context(), "patients", gateway)


def test_drop_dangling_and_merge_drafts():
    left = OntologyDraft(
        concepts=(SemanticConcept(concept_id="c0", label="A", description="a"),),
        mappings=(FieldMeaning(field_id="f0", concept_id="c0", description="ok"),),
        relations=(
            SemanticRelation(subject="c0", predicate="x", object="missing"),
        ),
        rules=(SemanticRule(concept_id="missing", description="drop me"),),
    )
    cleaned = _drop_dangling_graph(left)
    assert cleaned.relations == ()
    assert cleaned.rules == ()

    right = OntologyDraft(
        concepts=(SemanticConcept(concept_id="c1", label="B", description="b"),),
        mappings=(FieldMeaning(field_id="f1", concept_id="c1", description="ok"),),
        relations=(
            SemanticRelation(subject="c0", predicate="links", object="c1"),
        ),
    )
    context = _context()
    merged = _merge_drafts(context, [cleaned, right])
    assert {c.concept_id for c in merged.concepts} == {"c0", "c1"}
    assert {m.field_id for m in merged.mappings} == {"f0", "f1"}
    assert len(merged.relations) == 1



def test_historical_semantic_result_still_loads():
    from odge.semantic.models import SemanticResult
    from odge.semantic.type_system import SemanticType

    legacy = SemanticResult.model_validate(
        {
            "ordinal": 0,
            "name": "birth_date",
            "kind": "birth_date",
            "candidates": [],
            "review_required": True,
            "reason": "legacy",
            "type_system_version": "0.1.0",
        }
    )
    assert legacy.kind == SemanticType.BIRTH_DATE
    assert legacy.type_system_version == "0.1.0"


def test_temporal_role_defaults_and_anchor_link():
    context = _context()
    draft = OntologyDraft(
        concepts=(
            SemanticConcept(concept_id="c0", label="日期", description="手术日"),
            SemanticConcept(concept_id="c1", label="诊断", description="术前诊断"),
        ),
        mappings=(
            FieldMeaning(
                field_id="f0",
                concept_id="c0",
                description="手术日期",
                temporal_role="anchor",
            ),
            FieldMeaning(
                field_id="f1",
                concept_id="c1",
                description="术前诊断",
                temporal_role="timed",
                phase="preoperative",
                time_ref="f0",
            ),
        ),
    )
    validated = validate_draft(context, draft)
    assert validated.mappings[0].temporal_role == "anchor"
    assert validated.mappings[1].time_ref == "f0"


def test_temporal_ref_must_point_to_anchor():
    context = _context()
    draft = OntologyDraft(
        concepts=(SemanticConcept(concept_id="c1", label="A", description="desc"),),
        mappings=(
            FieldMeaning(field_id="f0", concept_id="c1", description="ok", temporal_role="none"),
            FieldMeaning(
                field_id="f1",
                concept_id=None,
                description="obs",
                temporal_role="timed",
                time_ref="f0",
            ),
        ),
    )
    with pytest.raises(ValueError, match="anchor"):
        validate_draft(context, draft)


def test_sanitize_drops_cross_batch_time_ref():
    from odge.ontology.llm_builder import _sanitize_temporal_refs

    draft = OntologyDraft(
        concepts=(SemanticConcept(concept_id="c0", label="A", description="a"),),
        mappings=(
            FieldMeaning(
                field_id="f0",
                concept_id="c0",
                description="obs",
                temporal_role="timed",
                time_ref="missing_anchor",
            ),
        ),
    )
    cleaned = _sanitize_temporal_refs(draft)
    assert cleaned.mappings[0].time_ref is None
