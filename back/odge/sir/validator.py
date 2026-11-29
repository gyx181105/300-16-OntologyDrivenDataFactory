"""Validate proposal integrity against its pinned ontology."""
from .models import SemanticField
from .types import MappingStatus, SIR_VERSION
from odge.ontology.concepts import OntologySnapshot

def validate_sir(field: SemanticField, snapshot: OntologySnapshot) -> None:
    if field.schema_version != SIR_VERSION:
        raise ValueError("Unsupported SIR version")
    if (field.provenance.ontology_id, field.provenance.ontology_version) != (snapshot.ontology_id, snapshot.version):
        raise ValueError("Ontology version mismatch")
    ids = {c.concept_id for c in snapshot.concepts}
    candidates = {c.concept_id: c for c in field.concept_candidates}
    if len(candidates) != len(field.concept_candidates) or not candidates.keys() <= ids:
        raise ValueError("Invalid concept candidates")
    if not field.review_required:
        raise ValueError("Proposal requires review")
    if field.status == MappingStatus.PROPOSED:
        selected = candidates.get(field.proposed_concept_id)
        if selected is None or selected.violations or selected.score <= 0:
            raise ValueError("Invalid proposed concept")
    elif field.proposed_concept_id is not None:
        raise ValueError("Unexpected proposed concept")
