from sqlalchemy import select
from app.models.project import Project

async def list_projects(session):
    return (await session.scalars(select(Project).where(
        Project.deleted_at.is_(None)).order_by(Project.id).limit(100))).all()

async def get_project(session, project_id):
    item = await session.get(Project, project_id)
    return item if item and not item.is_deleted else None
