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

from sqlalchemy import select
from starlette.concurrency import run_in_threadpool
from app.models.dataset import Dataset
from app.models.source import DataSource
from app.models.metadata import FieldMetadata
from app.services.inspection import inspect_snapshot

async def scoped_dataset(session, project_id, dataset_id):
    if not await get_project(session, project_id):
        raise HTTPException(404, "Project not found")
    query = select(Dataset).join(DataSource, Dataset.source_id == DataSource.id).where(
        Dataset.id == dataset_id, DataSource.project_id == project_id,
        Dataset.deleted_at.is_(None), DataSource.deleted_at.is_(None))
    dataset = await session.scalar(query)
    if dataset is None:
        raise HTTPException(404, "Dataset not found")
    return dataset

@router.get("/{dataset_id}/fields")
async def fields(project_id: str, dataset_id: str, request: Request):
    async with request.app.state.database.session() as session:
        await scoped_dataset(session, project_id, dataset_id)
        query = select(FieldMetadata).where(FieldMetadata.dataset_id == dataset_id).order_by(FieldMetadata.ordinal)
        return [{"id": f.id, "ordinal": f.ordinal, "physical_name": f.physical_name,
                 "physical_type": f.physical_type, "description": f.description, "nullable": f.nullable}
                for f in (await session.scalars(query)).all()]

@router.get("/{dataset_id}/profile")
async def profile(project_id: str, dataset_id: str, request: Request):
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        try:
            return await run_in_threadpool(inspect_snapshot, request.app.state.settings.storage.datasets_dir, dataset)
        except (ValueError, OSError):
            raise HTTPException(422, "Snapshot unavailable or invalid") from None

from app.services.semantic_inspection import semantic_inspection, graph_inspection

async def inspect_semantic_resource(project_id, dataset_id, request, operation):
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        try:
            return await run_in_threadpool(operation, request.app.state.settings.storage.datasets_dir, dataset)
        except (ValueError, OSError):
            raise HTTPException(422, "Snapshot unavailable or invalid") from None

@router.get("/{dataset_id}/semantics")
async def semantics(project_id: str, dataset_id: str, request: Request):
    return await inspect_semantic_resource(project_id, dataset_id, request, semantic_inspection)

@router.get("/{dataset_id}/context-graph")
async def context_graph(project_id: str, dataset_id: str, request: Request):
    return await inspect_semantic_resource(project_id, dataset_id, request, graph_inspection)

from app.services.ontology_inspection import load_ontology, align_snapshot

async def project_ontology(request, project):
    try:
        return await run_in_threadpool(load_ontology, request.app.state.settings.ontology, project)
    except FileNotFoundError:
        raise HTTPException(404, "Local ontology snapshot not installed") from None
    except NotImplementedError:
        raise HTTPException(503, "KEE provider not configured") from None
    except (ValueError, OSError):
        raise HTTPException(422, "Invalid ontology snapshot") from None

@router.get("/{dataset_id}/ontology")
async def ontology(project_id: str, dataset_id: str, request: Request):
    async with request.app.state.database.session() as session:
        await scoped_dataset(session, project_id, dataset_id)
        project = await get_project(session, project_id)
        return await project_ontology(request, project)

@router.get("/{dataset_id}/alignment")
async def alignment(project_id: str, dataset_id: str, request: Request):
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        project = await get_project(session, project_id)
        snapshot = await project_ontology(request, project)
        try:
            return await run_in_threadpool(align_snapshot, request.app.state.settings.storage.datasets_dir, dataset, snapshot)
        except (ValueError, OSError):
            raise HTTPException(422, "Alignment failed or snapshot invalid") from None

from pydantic import BaseModel, ConfigDict, Field
from odge.planner.models import FieldPolicy
from app.services.governance_preview import preview_plan

class PreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    policies: dict[str, FieldPolicy] = Field(min_length=1, max_length=15400)

@router.post("/{dataset_id}/governance-preview")
async def governance_preview(project_id: str, dataset_id: str, body: PreviewRequest, request: Request):
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        project = await get_project(session, project_id)
        snapshot = await project_ontology(request, project)
        try:
            return await run_in_threadpool(preview_plan, request.app.state.settings.storage.datasets_dir, dataset, snapshot, body.policies)
        except (ValueError, OSError):
            raise HTTPException(422, "Invalid policies, mapping or snapshot") from None
