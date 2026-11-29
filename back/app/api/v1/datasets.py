import csv
from fastapi import APIRouter, Request, HTTPException, UploadFile, File, Form
from app.repositories.project import get_project
from app.repositories.dataset import list_datasets
from app.services.dataset import import_csv

router = APIRouter(prefix="/projects/{project_id}/datasets", tags=["Datasets"])

def view(d):
    return {"id":d.id,"name":d.name,"row_count":d.row_count,"field_count":d.field_count}

@router.get("")
async def listing(project_id: str, request: Request):
    async with request.app.state.database.session() as session:
        if not await get_project(session, project_id):
            raise HTTPException(404, "Project not found")
        return [view(d) for d in await list_datasets(session, project_id)]

@router.post("", status_code=201)
async def upload(project_id: str, request: Request, file: UploadFile = File(...),
                 name: str = Form(..., min_length=1, max_length=200)):
    try:
        payload = await file.read(8*1024**2+1)
        async with request.app.state.database.transaction() as session:
            if not await get_project(session, project_id):
                raise HTTPException(404, "Project not found")
            d = await import_csv(session, request.app.state.settings.storage.datasets_dir,
                                 project_id, name, payload)
            return view(d)
    except (ValueError, csv.Error):
        raise HTTPException(422, "Invalid CSV or import budget exceeded") from None
    finally:
        await file.close()
