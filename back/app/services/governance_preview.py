"""Read-only plan preparation. No approval or execution authority."""
from uuid import uuid4
from app.services.dataset import load_snapshot
from odge.orchestrator.workflow import prepare
from odge.governance_ir.plan import plan_digest

def preview_plan(root, dataset, ontology, policies):
    table = load_snapshot(root, dataset)
    prepared = prepare(table, ontology, policies, source_id=dataset.source_id,
        table_id=dataset.id, snapshot_id=dataset.id, plan_id=uuid4().hex,
        mapping_revision=uuid4().hex)
    return {"plan": prepared.plan, "plan_hash": plan_digest(prepared.plan),
            "input_hash": prepared.input_hash, "status": "review_required",
            "execution_enabled": False}
