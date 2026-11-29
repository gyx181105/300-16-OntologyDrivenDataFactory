"""Read-only job endpoint until authenticated review is available."""
from fastapi import APIRouter, Request, HTTPException
from app.repositories.governance import get_job
import json

router = APIRouter(prefix="/jobs", tags=["Governance"])

@router.get("/{job_id}")
async def detail(job_id: str, request: Request):
    async with request.app.state.database.session() as session:
        job = await get_job(session, job_id)
        if job is None:
            raise HTTPException(404, "Job not found")
        return {"id":job.id,"dataset_id":job.dataset_id,"status":job.status,
                "report":json.loads(job.result_json) if job.result_json else None}
