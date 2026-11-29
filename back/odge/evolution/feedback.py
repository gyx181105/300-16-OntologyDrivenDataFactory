"""Capture feedback from an authenticated internal review service."""
from datetime import datetime, timezone
from odge.sir.models import SemanticField
from odge.sir.validator import validate_sir
from odge.ontology.concepts import OntologySnapshot
from odge.semantic.type_system import SemanticType
from .models import Feedback

def capture_feedback(field: SemanticField, snapshot: OntologySnapshot, *,
                     feedback_id: str, project_id: str, authenticated_reviewer_id: str,
                     decision: str, concept_id: str | None = None) -> Feedback:
    validate_sir(field, snapshot)
    if not authenticated_reviewer_id.strip():
        raise ValueError("Reviewer required")
    if decision == "accept" and (not concept_id or concept_id != field.proposed_concept_id):
        raise ValueError("Accepted concept must match proposal")
    if concept_id is not None:
        concept = next((c for c in snapshot.concepts if c.concept_id == concept_id), None)
        if concept is None:
            raise ValueError("Unknown concept")
        if concept.physical_types and field.physical_type not in concept.physical_types:
            raise ValueError("Physical type incompatible")
    return Feedback(feedback_id=feedback_id, project_id=project_id, source_id=field.source_id,
        table_id=field.table_id, field_id=field.field_id, field_name=field.physical_name,
        physical_type=field.physical_type, ontology_id=snapshot.ontology_id,
        ontology_version=snapshot.version, snapshot_id=field.provenance.snapshot_id,
        reviewer_id=authenticated_reviewer_id, reviewed_at=datetime.now(timezone.utc),
        decision=decision, concept_id=concept_id)
