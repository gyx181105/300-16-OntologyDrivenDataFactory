from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from app.models.project import Project
from app.repositories.project import list_projects

router = APIRouter(prefix="/projects", tags=["Projects"])

class ProjectInput(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)

def view(p):
    return {"id":p.id,"code":p.code,"name":p.name,"status":p.status}

@router.get("")
async def listing(request: Request):
    async with request.app.state.database.session() as session:
        return [view(p) for p in await list_projects(session)]

@router.post("", status_code=201)
async def create(body: ProjectInput, request: Request):
    try:
        async with request.app.state.database.transaction() as session:
            p = Project(code=body.code, name=body.name)
            session.add(p)
            await session.flush()
            return view(p)
    except (IntegrityError, ValueError):
        raise HTTPException(409, "Invalid or duplicate project") from None
