"""Two-stage local workflow: prepare proposals, then execute with trusted approval."""
from dataclasses import dataclass
import pyarrow as pa
from odge.profiling.profiler import profile_fields
from odge.semantic.classifier import SemanticClassifier
from odge.context.builder import build_graph
from odge.context.features import context_features
from odge.ontology.concepts import OntologySnapshot
from odge.ontology.alignment import OntologyAligner
from odge.matching.retriever import ConceptRetriever
from odge.sir.models import SemanticField
from odge.planner.models import FieldPolicy
from odge.planner.planner import build_plan
from odge.governance_ir.plan import GovernancePlan
from odge.runtime.executor import execute
from odge.runtime.lineage import table_digest
from .review_gate import Approval
from .state_machine import State, transition

@dataclass(frozen=True)
class PreparedWorkflow:
    fields: tuple[SemanticField, ...]
    plan: GovernancePlan
    input_hash: str
    state: State = State.REVIEW_REQUIRED

def prepare(table: pa.Table, snapshot: OntologySnapshot, policies: dict[str, FieldPolicy],
            *, source_id: str, table_id: str, snapshot_id: str,
            plan_id: str, mapping_revision: str) -> PreparedWorkflow:
    if table.num_rows > 100_000 or table.nbytes > 128*1024**2 or not table.num_columns:
        raise ValueError("Input exceeds workflow budget or has no columns")
    limit = min(10000, 2_000_000 // table.num_columns)
    if limit < 1:
        raise ValueError("Too many columns")
    names = table.column_names
    rows = zip(*(c.to_pylist() for c in table.slice(0, limit+1).columns), strict=True)
    profile = profile_fields(names, rows)
    classifier = SemanticClassifier()
    first = {f.ordinal: classifier.recognize(f) for f in profile.fields}
    context = context_features(build_graph(profile), first)
    aligner = OntologyAligner(ConceptRetriever(snapshot))
    digest = table_digest(table)
    fields = tuple(aligner.align(f, classifier.recognize(f, context=context.get(f.ordinal)),
        field_id=f"f{f.ordinal}", source_id=source_id, table_id=table_id,
        snapshot_id=snapshot_id, profile_ref=f"{digest}:{f.ordinal}") for f in profile.fields)
    plan = build_plan(list(fields), snapshot, policies, plan_id=plan_id,
                      mapping_revision=mapping_revision)
    return PreparedWorkflow(fields, plan, digest)

def run_prepared(prepared: PreparedWorkflow, table: pa.Table, *,
                 trusted_approval: Approval | None, trusted_snapshot_id: str,
                 trusted_input_hash: str):
    if prepared.state != State.REVIEW_REQUIRED:
        raise ValueError("Workflow not awaiting review")
    if prepared.input_hash != trusted_input_hash:
        raise ValueError("Prepared snapshot mismatch")
    schema = {f.field_id: f.physical_name for f in prepared.fields}
    result = execute(prepared.plan, schema, table, trusted_approval=trusted_approval,
                     trusted_snapshot_id=trusted_snapshot_id, trusted_input_hash=trusted_input_hash)
    return transition(transition(transition(prepared.state, State.APPROVED),
                                 State.RUNNING), State.VALIDATED), result
