"""Explicit ontology relations, not inferred field edges."""
from enum import StrEnum
from pydantic import BaseModel
from .concepts import OntologySnapshot

class RelationType(StrEnum):
    IS_A = "is_a"
    PART_OF = "part_of"
    RELATED_TO = "related_to"

class ConceptRelation(BaseModel):
    source: str
    target: str
    relation: RelationType

def validate_relations(snapshot: OntologySnapshot, relations: list[ConceptRelation]) -> None:
    ids = {c.concept_id for c in snapshot.concepts}
    parents = {i: [] for i in ids}
    for edge in relations:
        if edge.source not in ids or edge.target not in ids or edge.source == edge.target:
            raise ValueError("Invalid relation endpoints")
        if edge.relation == RelationType.IS_A:
            parents[edge.source].append(edge.target)
    from graphlib import TopologicalSorter, CycleError
    try:
        tuple(TopologicalSorter(parents).static_order())
    except CycleError as exc:
        raise ValueError("Cyclic is_a hierarchy") from exc
