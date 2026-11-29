"""Read-only job endpoint until authenticated review is available."""
from fastapi import APIRouter, Request, HTTPException
from app.repositories.governance import get_job
import json

router = APIRouter(prefix="/jobs", tags=["Governance"])

@router.get("/{job_id}")
async def detail(job_id: str, request: Request):
    await principal(request, "operator", "reviewer", "admin")
    async with request.app.state.database.session() as session:
        job = await get_job(session, job_id)
        if job is None:
            raise HTTPException(404, "Job not found")
        return {"id":job.id,"dataset_id":job.dataset_id,"status":job.status,
                "report":json.loads(job.result_json) if job.result_json else None}

from sqlalchemy import text, select
from app.models.job import GovernanceJob
from app.services.publishing import publish_result
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from app.core.governance_auth import principal
from app.api.v1.datasets import scoped_dataset, project_ontology, PreviewRequest
from app.repositories.project import get_project
from app.repositories.governance import get_review
from app.services.dataset import load_snapshot
from app.services.governance import prepare_job, approve_job, run_job
from odge.governance_ir.plan import GovernancePlan, plan_digest

def job_view(job):
    plan = GovernancePlan.model_validate_json(job.plan_json)
    return {"id": job.id, "status": job.status, "dataset_id": job.dataset_id,
            "plan": plan, "plan_hash": plan_digest(plan), "input_hash": job.input_hash,
            "report": json.loads(job.result_json) if job.result_json else None}

class ApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan_hash: str = Field(pattern=r"^[0-9a-f]{64}$")

async def scoped_job(session, project_id, dataset_id, job_id):
    dataset = await scoped_dataset(session, project_id, dataset_id)
    job = await get_job(session, job_id)
    if job is None or job.dataset_id != dataset.id:
        raise HTTPException(404, "Job not found")
    return dataset, job

@router.post("/projects/{project_id}/datasets/{dataset_id}", status_code=201)
async def create_job(project_id: str, dataset_id: str, body: PreviewRequest, request: Request):
    await principal(request, "operator")
    async with request.app.state.database.transaction() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        project = await get_project(session, project_id)
        ontology = await project_ontology(request, project)
        try:
            table = await run_in_threadpool(load_snapshot, request.app.state.settings.storage.datasets_dir, dataset)
            job = await prepare_job(session, dataset, table, ontology, body.policies)
            return job_view(job)
        except (ValueError, OSError):
            raise HTTPException(422, "Invalid governance input") from None

@router.get("/projects/{project_id}/datasets/{dataset_id}/{job_id}")
async def scoped_detail(project_id: str, dataset_id: str, job_id: str, request: Request):
    await principal(request, "operator", "reviewer")
    async with request.app.state.database.session() as session:
        _, job = await scoped_job(session, project_id, dataset_id, job_id)
        return job_view(job)

@router.post("/projects/{project_id}/datasets/{dataset_id}/{job_id}/approve")
async def approve(project_id: str, dataset_id: str, job_id: str, body: ApprovalRequest, request: Request):
    reviewer = await principal(request, "reviewer")
    async with request.app.state.database.transaction() as session:
        await session.execute(text("BEGIN IMMEDIATE"))
        _, job = await scoped_job(session, project_id, dataset_id, job_id)
        if job.status != "review_required" or job_view(job)["plan_hash"] != body.plan_hash:
            raise HTTPException(409, "Plan changed or not awaiting review")
        await approve_job(session, job, reviewer)
        return job_view(job)

@router.post("/projects/{project_id}/datasets/{dataset_id}/{job_id}/execute")
async def execute_job(project_id: str, dataset_id: str, job_id: str, request: Request):
    await principal(request, "operator")
    async with request.app.state.database.transaction() as session:
        await session.execute(text("BEGIN IMMEDIATE"))
        dataset, job = await scoped_job(session, project_id, dataset_id, job_id)
        review = await get_review(session, job_id)
        if job.status != "approved" or review is None:
            raise HTTPException(409, "Approved job required")
        try:
            table = await run_in_threadpool(load_snapshot, request.app.state.settings.storage.datasets_dir, dataset)
            result = await run_in_threadpool(run_job, job, dataset, table, review)
            manifest = await run_in_threadpool(publish_result, request.app.state.settings.storage.datasets_dir, job.id, result)
            report = json.loads(job.result_json)
            report["lineage"] = manifest
            job.result_json = json.dumps(report)
        except (ValueError, OSError, PermissionError):
            raise HTTPException(422, "Execution rejected") from None
        return job_view(job)

@router.get("/projects/{project_id}/datasets/{dataset_id}")
async def list_jobs(project_id: str, dataset_id: str, request: Request):
    await principal(request, "operator", "reviewer")
    async with request.app.state.database.session() as session:
        await scoped_dataset(session, project_id, dataset_id)
        jobs = await session.scalars(select(GovernanceJob).where(GovernanceJob.dataset_id == dataset_id).order_by(GovernanceJob.id).limit(100))
        return [job_view(job) for job in jobs]
