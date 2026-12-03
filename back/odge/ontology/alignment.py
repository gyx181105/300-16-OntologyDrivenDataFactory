"""Compose profile, lexical retrieval and SIR proposal (no rule classifier)."""
from odge.profiling.models import FieldProfile
from odge.semantic.models import SemanticResult, metadata_only_semantic
from odge.matching.retriever import ConceptRetriever
from odge.matching.scoring import score_concept
from odge.sir.models import SemanticField
from odge.sir.provenance import Provenance
from odge.sir.types import MappingStatus
from odge.sir.validator import validate_sir

class OntologyAligner:
    def __init__(self, retriever: ConceptRetriever, *, threshold=.60, margin=.08, top_k=5):
        if not 0 < threshold <= 1 or not 0 <= margin <= 1 or not 1 <= top_k <= 50:
            raise ValueError("Invalid alignment configuration")
        self.retriever = retriever
        self.threshold, self.margin, self.top_k = threshold, margin, top_k

    def align(self, field: FieldProfile, semantic: SemanticResult | None = None, *, field_id: str,
              source_id: str, table_id: str, snapshot_id: str, profile_ref: str) -> SemanticField:
        semantic = semantic or metadata_only_semantic(field.ordinal, field.name)
        if (field.ordinal, field.name) != (semantic.ordinal, semantic.name):
            raise ValueError("Semantic result does not match field")
        snapshot = self.retriever.snapshot
        concepts = self.retriever.retrieve(field.name, semantic.kind)
        ranked = sorted((score_concept(field, semantic, c) for c in concepts),
                        key=lambda c: (-c.score, c.concept_id))
        eligible = [c for c in ranked if not c.violations and c.score >= self.threshold]
        status, selected = MappingStatus.UNMAPPED, None
        if eligible:
            if len(ranked) > 1 and ranked[0].score-ranked[1].score < self.margin:
                status = MappingStatus.AMBIGUOUS
            else:
                status, selected = MappingStatus.PROPOSED, eligible[0].concept_id
        result = SemanticField(field_id=field_id, source_id=source_id, table_id=table_id,
            ordinal=field.ordinal, physical_name=field.name, physical_type=field.inferred_type,
            semantic_type=semantic.kind, concept_candidates=ranked[:self.top_k],
            proposed_concept_id=selected, status=status,
            provenance=Provenance(snapshot_id=snapshot_id, profile_ref=profile_ref,
                ontology_id=snapshot.ontology_id, ontology_version=snapshot.version,
                type_system_version=semantic.type_system_version))
        validate_sir(result, snapshot)
        return result
