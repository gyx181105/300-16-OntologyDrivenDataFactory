import pytest
from odge.profiling.profiler import profile_fields
from odge.semantic.classifier import SemanticClassifier
from odge.semantic.type_system import SemanticType as T
from odge.ontology.concepts import Concept, OntologySnapshot
from odge.ontology.relations import ConceptRelation, RelationType, validate_relations
from odge.ontology.alignment import OntologyAligner
from odge.matching.retriever import ConceptRetriever
from odge.sir.types import MappingStatus
from odge.sir.validator import validate_sir

def concept(id="person.id", physical="string"):
    return Concept(concept_id=id, label="患者编号", aliases=("PAT_ID",),
                   semantic_type=T.PERSON_IDENTIFIER, physical_types={physical})

def snapshot(*concepts):
    return OntologySnapshot(ontology_id="demo", version="1", concepts=concepts)

def align(s, name="PAT_ID", value="001"):
    field = profile_fields([name], [(value,)]).fields[0]
    semantic = SemanticClassifier().recognize(field)
    return OntologyAligner(ConceptRetriever(s)).align(field, semantic,
        field_id="f1", source_id="s1", table_id="t1", snapshot_id="snap1", profile_ref="p1")

def test_proposal():
    s = snapshot(concept())
    result = align(s)
    assert result.status == MappingStatus.PROPOSED
    assert result.proposed_concept_id == "person.id"
    assert result.review_required
    validate_sir(result, s)

def test_ambiguous():
    assert align(snapshot(concept("a"), concept("b"))).status == MappingStatus.AMBIGUOUS

def test_constraint():
    result = align(snapshot(concept(physical="decimal")))
    assert result.status == MappingStatus.UNMAPPED
    assert "physical_type_incompatible" in result.concept_candidates[0].violations

def test_unknown():
    assert align(snapshot(concept()), "Z003", "abc").status == MappingStatus.UNMAPPED

def test_version_mismatch():
    s = snapshot(concept())
    with pytest.raises(ValueError, match="version mismatch"):
        validate_sir(align(s), s.model_copy(update={"version": "2"}))

def test_cycle():
    s = snapshot(concept("a"), concept("b"))
    with pytest.raises(ValueError, match="Cyclic"):
        validate_relations(s, [ConceptRelation(source="a", target="b", relation=RelationType.IS_A),
                               ConceptRelation(source="b", target="a", relation=RelationType.IS_A)])

def test_duplicate_concept():
    with pytest.raises(ValueError, match="Duplicate"):
        snapshot(concept(), concept())
