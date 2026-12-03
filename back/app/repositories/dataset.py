from sqlalchemy import select
from app.models.dataset import Dataset
from app.models.source import DataSource

async def list_datasets(session, project_id):
    query = select(Dataset).join(DataSource, Dataset.source_id == DataSource.id).where(
        DataSource.project_id == project_id, DataSource.deleted_at.is_(None),
        Dataset.deleted_at.is_(None)).order_by(Dataset.id).limit(100)
    return (await session.scalars(query)).all()


async def get_dataset(session, project_id, dataset_id):
    query = select(Dataset).join(DataSource, Dataset.source_id == DataSource.id).where(
        Dataset.id == dataset_id,
        DataSource.project_id == project_id,
        Dataset.deleted_at.is_(None),
        DataSource.deleted_at.is_(None),
    )
    return await session.scalar(query)
