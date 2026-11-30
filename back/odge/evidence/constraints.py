"""以可信本体快照为准，不接受模型自报的约束结果。"""
from odge.ontology.concepts import OntologySnapshot

def violations(snapshot: OntologySnapshot, concept_id: str, physical_type: str, semantic_type: str) -> tuple[str, ...]:
    concept = next((c for c in snapshot.concepts if c.concept_id == concept_id), None)
    if concept is None:
        return ("unknown_concept",)
    errors = []
    if concept.physical_types and physical_type not in {str(x) for x in concept.physical_types}:
        errors.append("physical_type_mismatch")
    if semantic_type == "unknown" or semantic_type != str(concept.semantic_type):
        errors.append("semantic_type_unresolved")
    return tuple(errors)
