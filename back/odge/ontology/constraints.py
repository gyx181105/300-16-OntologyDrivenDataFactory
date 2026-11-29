"""Hard compatibility checks; no implicit unit conversion."""
from odge.profiling.models import FieldProfile
from odge.semantic.models import SemanticResult
from odge.semantic.type_system import SemanticType
from .concepts import Concept

def violations(field: FieldProfile, semantic: SemanticResult, concept: Concept) -> list[str]:
    result = []
    if concept.physical_types and field.inferred_type not in concept.physical_types:
        result.append("physical_type_incompatible")
    if semantic.kind != SemanticType.UNKNOWN and semantic.kind != concept.semantic_type:
        result.append("semantic_type_incompatible")
    return result
