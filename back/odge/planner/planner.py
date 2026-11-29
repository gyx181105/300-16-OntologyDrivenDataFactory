"""Build a single-snapshot plan from explicit field policies."""
from odge.sir.models import SemanticField
from odge.ontology.concepts import OntologySnapshot
from odge.governance_ir.plan import GovernancePlan
from odge.governance_ir.validator import validate_plan
from .models import FieldPolicy
from .rule_generator import generate_rules

def build_plan(fields: list[SemanticField], snapshot: OntologySnapshot,
               policies: dict[str, FieldPolicy], *, plan_id: str,
               mapping_revision: str, version: int = 1) -> GovernancePlan:
    if not fields or len({f.field_id for f in fields}) != len(fields):
        raise ValueError("Missing or duplicate fields")
    if len({f.physical_name for f in fields}) != len(fields):
        raise ValueError("Duplicate physical names")
    first = fields[0]
    scope = (first.source_id, first.table_id, first.provenance.snapshot_id)
    if any((f.source_id, f.table_id, f.provenance.snapshot_id) != scope for f in fields):
        raise ValueError("Mixed snapshot scope")
    schema = {f.field_id: f.physical_name for f in fields}
    if not policies.keys() <= schema.keys():
        raise ValueError("Unknown policy field")
    rules = tuple(rule for f in sorted(fields, key=lambda f: f.ordinal)
                  if f.field_id in policies
                  for rule in generate_rules(f, snapshot, policies[f.field_id]))
    plan = GovernancePlan(plan_id=plan_id, version=version, input_snapshot=scope[2],
        source_id=scope[0], table_id=scope[1], ontology_id=snapshot.ontology_id,
        ontology_version=snapshot.version, mapping_revision=mapping_revision, rules=rules)
    validate_plan(plan, schema)
    return plan
