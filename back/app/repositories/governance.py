from sqlalchemy import select
from app.models.job import GovernanceJob
from app.models.review import ReviewRecord

async def get_job(session, job_id):
    return await session.get(GovernanceJob, job_id)

async def get_review(session, job_id):
    return await session.scalar(select(ReviewRecord).where(ReviewRecord.job_id == job_id))
