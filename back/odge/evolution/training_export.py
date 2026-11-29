"""Opt-in metadata label export; caller must authorize project and de-identify names."""
from collections.abc import Iterable
from .models import Feedback

def export_labels(records: Iterable[Feedback], *, project_id: str,
                  allowed_field_names: frozenset[str]) -> list[dict[str, str]]:
    groups = {}
    for r in records:
        if r.project_id != project_id or r.field_name not in allowed_field_names:
            continue
        key = (r.source_id, r.table_id, r.field_name, r.physical_type,
               r.ontology_id, r.ontology_version)
        groups.setdefault(key, set()).add(r.concept_id)
    return [{"field_name": k[2], "physical_type": k[3], "ontology_id": k[4],
             "ontology_version": k[5], "concept_id": next(iter(ids))}
            for k, ids in sorted(groups.items()) if len(ids) == 1 and None not in ids]
