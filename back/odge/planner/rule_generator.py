"""Generate only explicitly configured rules from compatible SIR proposals."""
from odge.sir.models import SemanticField
from odge.sir.types import MappingStatus
from odge.sir.validator import validate_sir
from odge.ontology.concepts import OntologySnapshot
from odge.governance_ir.models import GovernanceRule
from odge.governance_ir.operators import Normalize, Validate
from .models import FieldPolicy

def generate_rules(field: SemanticField, snapshot: OntologySnapshot,
                   policy: FieldPolicy) -> tuple[GovernanceRule, ...]:
    validate_sir(field, snapshot)
    if field.status != MappingStatus.PROPOSED or not field.proposed_concept_id:
        raise ValueError("Mapping proposal required")
    concept = next(c for c in snapshot.concepts if c.concept_id == field.proposed_concept_id)
    if concept.physical_types and field.physical_type not in concept.physical_types:
        raise ValueError("Physical type incompatible")
    from odge.semantic.type_system import SemanticType
    if field.semantic_type != SemanticType.UNKNOWN and field.semantic_type != concept.semantic_type:
        raise ValueError("Semantic type incompatible")
    common = dict(field_id=field.field_id, concept_id=concept.concept_id)
    rules = []
    if policy.trim:
        if field.physical_type != "string":
            raise ValueError("Trim requires string field")
        rules.append(GovernanceRule(**common, rule_id=field.field_id+":trim",
            operator=Normalize(field=field.physical_name), reason="Explicit trim policy"))
    if policy.required:
        check = "non_blank" if field.physical_type == "string" else "not_null"
        rules.append(GovernanceRule(**common, rule_id=field.field_id+":required",
            operator=Validate(field=field.physical_name, check=check), reason="Explicit required policy"))
    return tuple(rules)
