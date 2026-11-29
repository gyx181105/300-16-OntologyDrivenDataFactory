"""Explainable deterministic concept scoring."""
from odge.semantic.encoder import normalize
from odge.semantic.models import SemanticResult
from odge.profiling.models import FieldProfile
from odge.ontology.concepts import Concept
from odge.ontology.constraints import violations
from odge.sir.models import ConceptCandidate

def score_concept(field: FieldProfile, semantic: SemanticResult, concept: Concept) -> ConceptCandidate:
    key = normalize(field.name)
    lexical = float(bool(key) and key in {normalize(a) for a in (concept.label, *concept.aliases)})
    semantic_score = max((c.score for c in semantic.candidates if c.kind == concept.semantic_type), default=0.0)
    physical = float(field.inferred_type in concept.physical_types)
    errors = violations(field, semantic, concept)
    score = .65*lexical + .25*semantic_score + .10*physical
    return ConceptCandidate(concept_id=concept.concept_id, score=0.0 if errors else score,
                            evidence={"lexical": lexical, "semantic": semantic_score, "physical": physical},
                            violations=errors)
