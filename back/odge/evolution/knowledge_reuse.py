"""Scoped exact-match feedback hints, never automatic approval."""
from collections.abc import Iterable
from odge.ontology.concepts import OntologySnapshot
from .models import Feedback

def reuse_hint(records: Iterable[Feedback], snapshot: OntologySnapshot, *,
               project_id: str, source_id: str, table_id: str,
               field_name: str, physical_type: str) -> str | None:
    scope = (project_id, source_id, table_id, field_name, physical_type,
             snapshot.ontology_id, snapshot.version)
    matched = [r for r in records if (r.project_id, r.source_id, r.table_id,
        r.field_name, r.physical_type, r.ontology_id, r.ontology_version) == scope]
    if not matched or any(r.decision == "reject" for r in matched):
        return None
    ids = {r.concept_id for r in matched}
    if len(ids) != 1:
        return None
    selected = next(iter(ids))
    return selected if any(c.concept_id == selected and
        (not c.physical_types or physical_type in c.physical_types)
        for c in snapshot.concepts) else None
