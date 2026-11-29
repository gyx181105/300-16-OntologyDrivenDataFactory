"""Local trusted service boundary; authentication must be supplied by caller."""
import json
from app.models.job import GovernanceJob
from app.models.review import ReviewRecord
from odge.orchestrator.workflow import prepare
from odge.orchestrator.review_gate import record_approval, Approval
from odge.governance_ir.plan import GovernancePlan
from odge.runtime.executor import execute
from odge.quality.report import build_report
from dataclasses import asdict
from uuid import uuid4

async def prepare_job(session, dataset, table, ontology, policies):
    prepared = prepare(table, ontology, policies, source_id=dataset.source_id,
        table_id=dataset.id, snapshot_id=dataset.id, plan_id=uuid4().hex,
        mapping_revision=uuid4().hex)
    if prepared.input_hash != dataset.content_hash:
        raise ValueError("Snapshot mismatch")
    job = GovernanceJob(dataset_id=dataset.id, status="review_required",
        plan_json=prepared.plan.model_dump_json(), input_hash=prepared.input_hash,
        schema_json=json.dumps({f.field_id:f.physical_name for f in prepared.fields}))
    session.add(job)
    await session.flush()
    return job

async def approve_job(session, job, reviewer_id):
    if job.status != "review_required":
        raise ValueError("Job not awaiting review")
    approval = record_approval(GovernancePlan.model_validate_json(job.plan_json),
        json.loads(job.schema_json), authenticated_reviewer_id=reviewer_id)
    session.add(ReviewRecord(job_id=job.id, approval_json=approval.model_dump_json()))
    job.status = "approved"
    await session.flush()

def run_job(job, dataset, table, review):
    if job.status != "approved" or job.dataset_id != dataset.id or review.job_id != job.id:
        raise ValueError("Job not approved or scope mismatch")
    result = execute(GovernancePlan.model_validate_json(job.plan_json), json.loads(job.schema_json),
        table, trusted_approval=Approval.model_validate_json(review.approval_json),
        trusted_snapshot_id=dataset.id, trusted_input_hash=dataset.content_hash)
    job.result_json = json.dumps(asdict(build_report(result)))
    job.status = "validated"
    return result
