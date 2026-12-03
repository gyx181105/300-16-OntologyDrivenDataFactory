"""Additive local development bootstrap; not a production migration."""
from infrastructure.database.base import Base
from app.models import (
    project,
    source,
    dataset,
    metadata,
    job,
    review,
    auth,
    feedback,
    job_v2,
    result_v2,
    asset_v2,
    sir_v2,
    llm_usage,
    training_build,
)

async def bootstrap(manager):
    async with manager.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
