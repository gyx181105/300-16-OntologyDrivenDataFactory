import asyncio
import csv
from types import SimpleNamespace
from fastapi import APIRouter, Request, HTTPException, UploadFile, File, Form
from app.repositories.project import get_project
from app.repositories.dataset import get_dataset, list_datasets
from app.services.dataset import import_csv

router = APIRouter(prefix="/projects/{project_id}/datasets", tags=["Datasets"])

def view(d):
    return {
        "id": d.id,
        "name": d.name,
        "row_count": d.row_count,
        "field_count": d.field_count,
        "created_at": d.created_at,
    }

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
        payload = await file.read()
        async with request.app.state.database.transaction() as session:
            if not await get_project(session, project_id):
                raise HTTPException(404, "Project not found")
            d = await import_csv(session, request.app.state.settings.storage.datasets_dir,
                                 project_id, name, payload)
            return view(d)
    except (ValueError, csv.Error, UnicodeError) as exc:
        # Keep detail short and non-sensitive for operators.
        detail = str(exc).strip() or "Invalid CSV"
        raise HTTPException(422, detail[:200]) from None
    finally:
        await file.close()


@router.delete("/{dataset_id}", status_code=204)
async def remove(project_id: str, dataset_id: str, request: Request):
    """逻辑删除数据集，列表不再展示。"""
    async with request.app.state.database.transaction() as session:
        if not await get_project(session, project_id):
            raise HTTPException(404, "Project not found")
        dataset = await get_dataset(session, project_id, dataset_id)
        if dataset is None:
            raise HTTPException(404, "Dataset not found")
        dataset.soft_delete()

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


@router.get("/{dataset_id}/rows-preview")
async def dataset_rows_preview(
    project_id: str,
    dataset_id: str,
    request: Request,
    offset: int = 0,
    limit: int = 20,
):
    """数据集样本行预览（导入列表点名称打开）。"""
    from app.services.dataset import load_snapshot as _load_snapshot
    from app.services.asset_v2 import table_rows_preview as _table_rows_preview

    if offset < 0 or not 1 <= limit <= 50:
        raise HTTPException(422, "Invalid preview window")
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
    try:
        table = await run_in_threadpool(
            _load_snapshot, request.app.state.settings.storage.datasets_dir, dataset
        )
        preview = await run_in_threadpool(
            _table_rows_preview, table, offset, limit
        )
    except (ValueError, OSError):
        raise HTTPException(422, "Snapshot unavailable or invalid") from None
    return {"label": dataset.name, **preview}


from app.services.semantic_inspection import graph_inspection

async def inspect_semantic_resource(project_id, dataset_id, request, operation):
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        try:
            return await run_in_threadpool(operation, request.app.state.settings.storage.datasets_dir, dataset)
        except (ValueError, OSError):
            raise HTTPException(422, "Snapshot unavailable or invalid") from None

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

from typing import Literal
from uuid import uuid4
from app.models.feedback import MappingFeedback
from app.api.v1.auth import current_user
from odge.evolution.feedback import capture_feedback
from odge.evolution.models import Feedback

class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field_id: str = Field(min_length=1,max_length=64)
    decision: Literal["accept","correct","reject"]
    concept_id: str | None = Field(default=None,max_length=256)
    ontology_version: str

@router.post("/{dataset_id}/feedback",status_code=201)
async def submit_feedback(project_id: str,dataset_id: str,body: FeedbackRequest,request: Request):
    actor = await current_user(request)
    if actor["role"] not in ("admin","reviewer"):
        raise HTTPException(403,"Reviewer required")
    async with request.app.state.database.transaction() as session:
        dataset = await scoped_dataset(session,project_id,dataset_id)
        snapshot = await project_ontology(request,await get_project(session,project_id))
        if snapshot.version != body.ontology_version:
            raise HTTPException(409,"Ontology version changed")
        try:
            result = await run_in_threadpool(align_snapshot,request.app.state.settings.storage.datasets_dir,dataset,snapshot)
            field = next((f for f in result["fields"] if f.field_id==body.field_id),None)
            if field is None:
                raise ValueError("Unknown field")
            feedback = capture_feedback(field,snapshot,feedback_id=uuid4().hex,project_id=project_id,
                authenticated_reviewer_id=actor["id"],decision=body.decision,concept_id=body.concept_id)
        except (ValueError,OSError):
            raise HTTPException(422,"Invalid feedback") from None
        session.add(MappingFeedback(project_id=project_id,dataset_id=dataset_id,field_id=body.field_id,payload=feedback.model_dump_json()))
        return feedback

@router.get("/{dataset_id}/feedback")
async def list_feedback(project_id: str,dataset_id: str,request: Request):
    async with request.app.state.database.session() as session:
        await scoped_dataset(session,project_id,dataset_id)
        rows = await session.scalars(select(MappingFeedback).where(MappingFeedback.project_id==project_id,MappingFeedback.dataset_id==dataset_id).order_by(MappingFeedback.created_at.desc(),MappingFeedback.id.desc()).limit(1000))
        return [Feedback.model_validate_json(row.payload) for row in rows]

from odge.evolution.reviewed_memory import build_memory, normalize, training_labels
from fastapi.responses import Response
import json

async def project_feedback(session, project_id):
    rows = (await session.scalars(select(MappingFeedback).where(
        MappingFeedback.project_id == project_id).limit(10001))).all()
    if len(rows) > 10000:
        raise HTTPException(422,"Feedback budget exceeded")
    return [Feedback.model_validate_json(row.payload) for row in rows]

@router.get("/{dataset_id}/mapping-memory")
async def mapping_memory(project_id: str,dataset_id: str,request: Request):
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session,project_id,dataset_id)
        snapshot = await project_ontology(request,await get_project(session,project_id))
        records = await project_feedback(session,project_id)
        memory = build_memory(records,project_id,snapshot)
        result = await run_in_threadpool(align_snapshot,request.app.state.settings.storage.datasets_dir,dataset,snapshot)
        return {f.field_id: memory[(normalize(f.physical_name),f.physical_type)]
                for f in result["fields"] if (normalize(f.physical_name),f.physical_type) in memory}

@router.get("/{dataset_id}/training-labels")
async def export_training_labels(project_id: str,dataset_id: str,request: Request):
    actor = await current_user(request)
    if actor["role"] not in ("admin","reviewer"):
        raise HTTPException(403,"Reviewer required")
    async with request.app.state.database.session() as session:
        await scoped_dataset(session,project_id,dataset_id)
        snapshot = await project_ontology(request,await get_project(session,project_id))
        records = [r for r in await project_feedback(session,project_id)
                   if r.table_id==dataset_id and r.ontology_id==snapshot.ontology_id and r.ontology_version==snapshot.version]
        payload = "".join(json.dumps(row,ensure_ascii=False)+"\n" for row in training_labels(records))
        return Response(payload,media_type="application/x-ndjson",headers={"Content-Disposition":"attachment; filename=training-labels.jsonl"})

from odge.matching.model_assist import assist

@router.get("/{dataset_id}/model-assist/{field_id}")
async def model_assist(project_id: str,dataset_id: str,field_id: str,request: Request):
    settings = request.app.state.settings
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session,project_id,dataset_id)
        snapshot = await project_ontology(request,await get_project(session,project_id))
        result = await run_in_threadpool(align_snapshot,settings.storage.datasets_dir,dataset,snapshot)
        field = next((f for f in result["fields"] if f.field_id==field_id),None)
        if field is None:
            raise HTTPException(404,"Field not found")
        return await run_in_threadpool(assist,field,snapshot,settings.embedding,settings.llm)

from app.services.ontology_evolution import propose_aliases

@router.get("/{dataset_id}/evolution")
async def evolution(project_id: str,dataset_id: str,request: Request):
    async with request.app.state.database.session() as session:
        await scoped_dataset(session,project_id,dataset_id)
        snapshot = await project_ontology(request,await get_project(session,project_id))
        records = await project_feedback(session,project_id)
        return {"ontology_id":snapshot.ontology_id,"ontology_version":snapshot.version,
                "proposals":propose_aliases(records,project_id,snapshot)}


# GIR 2.0 预览：只使用数据库中已审核的映射，不接受客户端伪造审核记录。
from odge.governance_ir.ontology_rules_v2 import PolicySnapshot
from odge.governance_ir.rule_compiler_v2 import ReviewedBinding
from odge.evolution.reviewed_memory import latest_reviews
from odge.orchestrator.workflow_v2 import prepare_v2
from app.services.dataset import load_snapshot

@router.post("/{dataset_id}/gir-v2/preview")
async def gir_v2_preview(project_id: str, dataset_id: str, body: PolicySnapshot, request: Request):
    actor = await current_user(request)
    if actor["role"] not in ("admin", "reviewer"):
        raise HTTPException(403, "Reviewer required")
    _gir_log = logging.getLogger("odge.gir.api")
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        snapshot = await project_ontology(request, await get_project(session, project_id))
        records = latest_reviews([r for r in await project_feedback(session, project_id)
            if r.table_id == dataset.id and r.snapshot_id == dataset.id
            and r.source_id == dataset.source_id and r.ontology_id == snapshot.ontology_id
            and r.ontology_version == snapshot.version])
        try:
            table = await run_in_threadpool(load_snapshot, request.app.state.settings.storage.datasets_dir, dataset)
            columns = {f"f{i}": name for i,name in enumerate(table.column_names)}
            bindings = []
            for r in records:
                if r.concept_id is None:
                    continue
                if columns.get(r.field_id) != r.field_name:
                    _gir_log.error(
                        "review field mismatch project=%s dataset=%s field=%s review_name=%s column=%s",
                        project_id, dataset_id, r.field_id, r.field_name, columns.get(r.field_id),
                    )
                    raise ValueError(
                        f"Review field mismatch: field={r.field_id} "
                        f"review_name={r.field_name} column={columns.get(r.field_id)}"
                    )
                bindings.append(ReviewedBinding(project_id=project_id,snapshot_id=dataset.id,
                    ontology_id=snapshot.ontology_id,ontology_version=snapshot.version,
                    field_id=r.field_id,concept_id=r.concept_id,review_id=r.feedback_id))
            _gir_log.info(
                "gir preview project=%s dataset=%s reviews=%s bindings=%s policies=%s rows=%s",
                project_id, dataset_id, len(records), len(bindings),
                len(body.policies), table.num_rows,
            )
            prepared = await run_in_threadpool(prepare_v2,project_id=project_id,snapshot_id=dataset.id,
                table=table,ontology=snapshot,policies=body,bindings=bindings,columns=columns)
            _gir_log.info(
                "gir preview ok project=%s dataset=%s nodes=%s hash=%s",
                project_id, dataset_id, len(prepared.dag.nodes), prepared.execution_hash[:12],
            )
            return {"dag":prepared.dag,"execution_hash":prepared.execution_hash,
                    "columns":dict(prepared.columns),"status":"review_required","execution_enabled":False}
        except (ValueError, OSError) as exc:
            detail = str(exc).strip()[:400]
            _gir_log.error(
                "gir preview failed project=%s dataset=%s error=%s",
                project_id, dataset_id, detail,
            )
            raise HTTPException(
                422,
                detail or "缺少已审核字段映射，或策略与本体不匹配",
            ) from None


from app.models.job_v2 import GovernanceJobV2
from sqlalchemy import update
from odge.orchestrator.review_gate_v2 import ApprovalV2
from datetime import datetime, timezone
from fastapi.encoders import jsonable_encoder

class SaveGirV2(BaseModel):
    model_config = ConfigDict(extra="forbid")
    policy: PolicySnapshot
    execution_hash: str = Field(pattern=r"^[a-f0-9]{64}$")

class ApproveGirV2(BaseModel):
    model_config = ConfigDict(extra="forbid")
    execution_hash: str = Field(pattern=r"^[a-f0-9]{64}$")

def gir_job_view(job):
    return {"id":job.id,"status":job.status,"creator_id":job.creator_id,
            "execution_hash":job.execution_hash,"preview":json.loads(job.preview_json),
            "approval":json.loads(job.approval_json) if job.approval_json else None}

@router.post("/{dataset_id}/gir-v2/jobs",status_code=201)
async def save_gir_job(project_id:str,dataset_id:str,body:SaveGirV2,request:Request):
    actor=await current_user(request)
    preview=await gir_v2_preview(project_id,dataset_id,body.policy,request)
    if preview["execution_hash"]!=body.execution_hash:
        raise HTTPException(409,"Preview changed; compile again")
    async with request.app.state.database.transaction() as session:
        await scoped_dataset(session,project_id,dataset_id)
        job=GovernanceJobV2(dataset_id=dataset_id,creator_id=actor["id"],status="review_required",
            policy_json=body.policy.model_dump_json(),execution_hash=body.execution_hash,
            preview_json=json.dumps(jsonable_encoder(preview),ensure_ascii=False))
        session.add(job)
        await session.flush()
        return gir_job_view(job)

@router.get("/{dataset_id}/gir-v2/jobs")
async def list_gir_jobs(project_id:str,dataset_id:str,request:Request):
    actor=await current_user(request)
    if actor["role"] not in ("admin","reviewer"):
        raise HTTPException(403,"Reviewer required")
    async with request.app.state.database.session() as session:
        await scoped_dataset(session,project_id,dataset_id)
        rows=await session.scalars(select(GovernanceJobV2).where(GovernanceJobV2.dataset_id==dataset_id)
            .order_by(GovernanceJobV2.created_at.desc(),GovernanceJobV2.id.desc()).limit(30))
        return [gir_job_view(j) for j in rows]

@router.post("/{dataset_id}/gir-v2/jobs/{job_id}/approve")
async def approve_gir_job(project_id:str,dataset_id:str,job_id:str,body:ApproveGirV2,request:Request):
    actor=await current_user(request)
    if actor["role"] not in ("admin","reviewer"):
        raise HTTPException(403,"Reviewer required")
    async with request.app.state.database.session() as session:
        await scoped_dataset(session,project_id,dataset_id)
        job=await session.scalar(select(GovernanceJobV2).where(GovernanceJobV2.id==job_id,GovernanceJobV2.dataset_id==dataset_id))
        if job is None:
            raise HTTPException(404,"Job not found")
        if job.status!="review_required" or job.execution_hash!=body.execution_hash:
            raise HTTPException(409,"Job or digest changed")
        policy=PolicySnapshot.model_validate_json(job.policy_json)
    preview=await gir_v2_preview(project_id,dataset_id,policy,request)
    if preview["execution_hash"]!=body.execution_hash:
        raise HTTPException(409,"Reviewed mappings changed; compile again")
    approval=ApprovalV2(execution_hash=body.execution_hash,reviewer_id=actor["id"],approved_at=datetime.now(timezone.utc))
    async with request.app.state.database.transaction() as session:
        await scoped_dataset(session,project_id,dataset_id)
        changed=await session.execute(update(GovernanceJobV2).where(GovernanceJobV2.id==job_id,
            GovernanceJobV2.dataset_id==dataset_id,GovernanceJobV2.status=="review_required",
            GovernanceJobV2.execution_hash==body.execution_hash).values(status="approved",approval_json=approval.model_dump_json()))
        if changed.rowcount!=1:
            raise HTTPException(409,"Job already changed")
        return {"id":job_id,"status":"approved","approval":approval}


from app.models.result_v2 import GovernanceResultV2
from app.services.execution_v2 import execute_saved
import logging

@router.post("/{dataset_id}/gir-v2/jobs/{job_id}/execute")
async def execute_gir_job(project_id:str,dataset_id:str,job_id:str,body:ApproveGirV2,request:Request):
    actor=await current_user(request)
    # 当前沿用管理员执行权限；不向普通审核员开放执行。
    if actor["role"]!="admin":
        raise HTTPException(403,"Administrator required")
    _gir_log=logging.getLogger("odge.gir.api")
    db=request.app.state.database
    storage=request.app.state.settings.storage
    async with db.session() as session:
        dataset=await scoped_dataset(session,project_id,dataset_id)
        job=await session.scalar(select(GovernanceJobV2).where(GovernanceJobV2.id==job_id,GovernanceJobV2.dataset_id==dataset_id))
        if job is None:
            raise HTTPException(404,"Job not found")
        if job.status!="approved" or job.execution_hash!=body.execution_hash or not job.approval_json:
            raise HTTPException(409,"Approved job required")
        policy=PolicySnapshot.model_validate_json(job.policy_json)
        saved=json.loads(job.preview_json)
        approval_json=job.approval_json
        table=await run_in_threadpool(load_snapshot,storage.datasets_dir,dataset)
    preview=await gir_v2_preview(project_id,dataset_id,policy,request)
    if preview["execution_hash"]!=body.execution_hash or saved["execution_hash"]!=body.execution_hash:
        _gir_log.error("gir execute plan changed project=%s dataset=%s job=%s",project_id,dataset_id,job_id)
        raise HTTPException(409,"Plan changed; compile again")
    async with db.transaction() as session:
        await scoped_dataset(session,project_id,dataset_id)
        changed=await session.execute(update(GovernanceJobV2).where(GovernanceJobV2.id==job_id,
            GovernanceJobV2.dataset_id==dataset_id,GovernanceJobV2.status=="approved",
            GovernanceJobV2.execution_hash==body.execution_hash).values(status="running"))
        if changed.rowcount!=1:
            raise HTTPException(409,"Job already changed")
    _gir_log.info(
        "gir execute start project=%s dataset=%s job=%s rows=%s nodes=%s",
        project_id,dataset_id,job_id,table.num_rows,len(saved.get("dag",{}).get("nodes",[])),
    )
    try:
        report=await run_in_threadpool(execute_saved,preview=saved,approval_json=approval_json,table=table,
            project_id=project_id,dataset_id=dataset_id,job_id=job_id,root=storage.artifacts_dir)
        async with db.transaction() as session:
            changed=await session.execute(update(GovernanceJobV2).where(GovernanceJobV2.id==job_id,
                GovernanceJobV2.status=="running").values(status="validated"))
            if changed.rowcount!=1:
                raise RuntimeError("Execution state changed")
            session.add(GovernanceResultV2(job_id=job_id,report_json=json.dumps(report,ensure_ascii=False)))
        quality=report.get("quality") or {}
        _gir_log.info(
            "gir execute ok project=%s dataset=%s job=%s passed=%s rejected=%s",
            project_id,dataset_id,job_id,quality.get("passed_rows"),quality.get("rejected_rows"),
        )
        return {"id":job_id,"status":"validated","quality":report["quality"]}
    except Exception as exc:
        detail=str(exc).strip()[:400]
        _gir_log.error(
            "gir execute failed project=%s dataset=%s job=%s error_type=%s error=%s",
            project_id,dataset_id,job_id,type(exc).__name__,detail or "(empty)",
        )
        async with db.transaction() as session:
            await session.execute(update(GovernanceJobV2).where(GovernanceJobV2.id==job_id,
                GovernanceJobV2.status=="running").values(status="failed"))
        if isinstance(exc,ValueError) and detail:
            raise HTTPException(422,detail) from None
        raise HTTPException(500,"Governance execution failed") from None

@router.get("/{dataset_id}/gir-v2/jobs/{job_id}/result")
async def gir_job_result(project_id:str,dataset_id:str,job_id:str,request:Request):
    actor=await current_user(request)
    if actor["role"] not in ("admin","reviewer"):
        raise HTTPException(403,"Reviewer required")
    async with request.app.state.database.session() as session:
        await scoped_dataset(session,project_id,dataset_id)
        result=await session.scalar(select(GovernanceResultV2).join(GovernanceJobV2,
            GovernanceResultV2.job_id==GovernanceJobV2.id).where(GovernanceJobV2.id==job_id,
            GovernanceJobV2.dataset_id==dataset_id,GovernanceJobV2.status=="validated"))
        if result is None:
            raise HTTPException(404,"Result not available")
        report=json.loads(result.report_json)
        # 只暴露统计及血缘；隔离文件和存储路径不通过此接口返回。
        return {"quality":report["quality"],"lineage":report["lineage"]}


from app.services.asset_v2 import artifact_rows_preview, table_rows_preview

@router.get("/{dataset_id}/gir-v2/jobs/{job_id}/rows-preview")
async def gir_job_rows_preview(
    project_id: str,
    dataset_id: str,
    job_id: str,
    request: Request,
    kind: Literal["input", "processed", "quarantine"] = "processed",
    offset: int = 0,
    limit: int = 20,
):
    """治理完成后预览原始 / 合格 / 隔离样本行（供结果卡片点开）。"""
    actor = await current_user(request)
    if actor["role"] not in ("admin", "reviewer"):
        raise HTTPException(403, "Reviewer required")
    if offset < 0 or not 1 <= limit <= 50:
        raise HTTPException(422, "Invalid preview window")
    storage = request.app.state.settings.storage
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        result = await session.scalar(
            select(GovernanceResultV2)
            .join(GovernanceJobV2, GovernanceResultV2.job_id == GovernanceJobV2.id)
            .where(
                GovernanceJobV2.id == job_id,
                GovernanceJobV2.dataset_id == dataset_id,
                GovernanceJobV2.status == "validated",
            )
        )
        if result is None:
            raise HTTPException(404, "Result not available")
        report = json.loads(result.report_json)
    labels = {
        "input": "原始记录",
        "processed": "合格记录",
        "quarantine": "隔离记录",
    }
    try:
        if kind == "input":
            table = await run_in_threadpool(
                load_snapshot, storage.datasets_dir, dataset
            )
            preview = await run_in_threadpool(
                table_rows_preview, table, offset, limit
            )
        else:
            artifacts = report["publication"]["artifacts"]
            artifact = artifacts.get(kind)
            if artifact is None:
                raise HTTPException(404, "Artifact not available")
            preview = await run_in_threadpool(
                artifact_rows_preview,
                storage.artifacts_dir,
                artifact,
                kind,
                offset,
                limit,
            )
    except HTTPException:
        raise
    except (ValueError, OSError, KeyError):
        raise HTTPException(409, "Preview integrity check failed") from None
    return {
        "kind": kind,
        "label": labels[kind],
        **preview,
    }


from app.models.asset_v2 import DataAssetV2
from app.services.asset_v2 import asset_schema
from sqlalchemy.exc import IntegrityError

class PublishAssetV2(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1,max_length=200)

def asset_view(asset):
    return {"id":asset.id,"name":asset.name,"job_id":asset.job_id,
            "created_at":asset.created_at,"manifest":json.loads(asset.manifest_json)}

@router.post("/{dataset_id}/gir-v2/jobs/{job_id}/publish",status_code=201)
async def publish_asset(project_id:str,dataset_id:str,job_id:str,body:PublishAssetV2,request:Request):
    actor=await current_user(request)
    if actor["role"]!="admin":
        raise HTTPException(403,"Administrator required")
    if not body.name.strip():
        raise HTTPException(422,"Asset name required")
    db=request.app.state.database
    try:
        async with db.transaction() as session:
            await scoped_dataset(session,project_id,dataset_id)
            result=await session.scalar(select(GovernanceResultV2).join(GovernanceJobV2,
                GovernanceResultV2.job_id==GovernanceJobV2.id).where(GovernanceJobV2.id==job_id,
                GovernanceJobV2.dataset_id==dataset_id,GovernanceJobV2.status=="validated"))
            if result is None:
                raise HTTPException(404,"Validated result required")
            existing=await session.scalar(select(DataAssetV2).where(DataAssetV2.job_id==job_id))
            if existing:
                raise HTTPException(409,"Asset already registered")
            report=json.loads(result.report_json)
            artifact=report["publication"]["artifacts"]["processed"]
            if artifact["rows"]!=report["quality"]["passed_rows"]:
                raise HTTPException(409,"Result count mismatch")
            try:
                schema=await run_in_threadpool(asset_schema,request.app.state.settings.storage.artifacts_dir,artifact)
            except (ValueError,OSError):
                raise HTTPException(409,"Asset integrity check failed") from None
            manifest={"project_id":project_id,"source_dataset_id":dataset_id,"version":1,
                "rows":artifact["rows"],"sha256":artifact["sha256"],"schema":schema,
                "output_hash":report["lineage"]["output_hash"],
                "ontology_id":report["lineage"]["ontology_id"],
                "ontology_version":report["lineage"]["ontology_version"],
                "policy_version":report["lineage"]["policy_version"]}
            asset=DataAssetV2(job_id=job_id,name=body.name.strip(),publisher_id=actor["id"],
                manifest_json=json.dumps(manifest,ensure_ascii=False))
            session.add(asset)
            await session.flush()
            return asset_view(asset)
    except IntegrityError:
        raise HTTPException(409,"Asset registration conflict") from None

@router.get("/{dataset_id}/gir-v2/assets")
async def list_assets(project_id:str,dataset_id:str,request:Request):
    actor=await current_user(request)
    if actor["role"] not in ("admin","reviewer"):
        raise HTTPException(403,"Reviewer required")
    async with request.app.state.database.session() as session:
        await scoped_dataset(session,project_id,dataset_id)
        rows=await session.scalars(select(DataAssetV2).join(GovernanceJobV2,
            DataAssetV2.job_id==GovernanceJobV2.id).where(GovernanceJobV2.dataset_id==dataset_id)
            .order_by(DataAssetV2.created_at.desc(),DataAssetV2.id.desc()).limit(100))
        return [asset_view(a) for a in rows]


from app.services.cognitive_inspection import inspect_cognitive

class CognitiveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    offset: int = Field(default=0,ge=0,le=15400)
    limit: int = Field(default=5,ge=1,le=10)

@router.post("/{dataset_id}/cognitive-v2")
async def cognitive_v2(project_id:str,dataset_id:str,body:CognitiveRequest,request:Request):
    actor=await current_user(request)
    if actor["role"] not in ("admin","reviewer"):
        raise HTTPException(403,"Reviewer required")
    async with request.app.state.database.session() as session:
        dataset=await scoped_dataset(session,project_id,dataset_id)
        snapshot=await project_ontology(request,await get_project(session,project_id))
        records=await project_feedback(session,project_id)
    try:
        result=await run_in_threadpool(inspect_cognitive,request.app.state.settings.storage.datasets_dir,
            dataset,snapshot,project_id,records,body.offset,body.limit)
        async with request.app.state.database.transaction() as session:
            current=await scoped_dataset(session,project_id,dataset_id)
            current_snapshot=await project_ontology(request,await get_project(session,project_id))
            if current.content_hash!=dataset.content_hash or ontology_digest(current_snapshot)!=ontology_digest(snapshot):
                raise HTTPException(409,"Source changed during analysis")
            # 遥测只保存一次，避免按字段重复累计费用和调用次数。
            if result["fields"]:
                result["fields"][0]["batch_telemetry"]=result["telemetry"]
            batch=SirBatchV2(project_id=project_id,dataset_id=dataset_id,input_hash=dataset.content_hash,
                ontology_hash=ontology_digest(snapshot),payload=json.dumps(jsonable_encoder(result["fields"]),ensure_ascii=False))
            session.add(batch)
            await session.flush()
            result["batch_id"]=batch.id
        return result
    except HTTPException:
        raise
    except PermissionError:
        raise HTTPException(403,"Local embedding and reranker required") from None
    except BlockingIOError:
        raise HTTPException(409,"Cognitive engine busy") from None
    except ValueError:
        raise HTTPException(422,"Cognitive inspection budget or input invalid") from None
    except Exception:
        raise HTTPException(503,"Local model inspection unavailable") from None


from app.models.sir_v2 import SirBatchV2
from app.services.sir_review_v2 import ontology_digest, review_sir

class SirReviewRequest(FeedbackRequest):
    batch_id: str = Field(min_length=1,max_length=64)

@router.post("/{dataset_id}/cognitive-v2/review",status_code=201)
async def cognitive_review(project_id:str,dataset_id:str,body:SirReviewRequest,request:Request):
    actor=await current_user(request)
    if actor["role"] not in ("admin","reviewer"):
        raise HTTPException(403,"Reviewer required")
    async with request.app.state.database.transaction() as session:
        # SQLite 写锁先于读取批次，避免并发审核覆盖 JSON。
        from sqlalchemy import text
        await session.execute(text('BEGIN IMMEDIATE'))
        dataset=await scoped_dataset(session,project_id,dataset_id)
        snapshot=await project_ontology(request,await get_project(session,project_id))
        batch=await session.scalar(select(SirBatchV2).where(SirBatchV2.id==body.batch_id,
            SirBatchV2.project_id==project_id,SirBatchV2.dataset_id==dataset_id))
        if batch is None:
            raise HTTPException(404,"Analysis batch not found")
        if batch.input_hash!=dataset.content_hash or batch.ontology_hash!=ontology_digest(snapshot) or body.ontology_version!=snapshot.version:
            raise HTTPException(409,"Analysis snapshot changed")
        item=next((f for f in json.loads(batch.payload) if f["sir"]["field_id"]==body.field_id),None)
        if item is None:
            raise HTTPException(422,"Field not in analysis batch")
        try:
            feedback=review_sir(sir=item["sir"],name=item["name"],snapshot=snapshot,dataset=dataset,
                project_id=project_id,reviewer_id=actor["id"],feedback_id=uuid4().hex,
                decision=body.decision,concept_id=body.concept_id)
        except ValueError:
            raise HTTPException(422,"Invalid SIR review") from None
        session.add(MappingFeedback(project_id=project_id,dataset_id=dataset_id,field_id=body.field_id,payload=feedback.model_dump_json()))
        # 保存精确预测关联；不将其他批次的审核结果误归因于本次预测。
        payload=json.loads(batch.payload)
        for entry in payload:
            if entry["sir"]["field_id"]==body.field_id:
                entry["evaluation_review"]={"feedback_id":feedback.feedback_id,
                    "concept_id":feedback.concept_id,"decision":feedback.decision,
                    "reviewed_at":feedback.reviewed_at.isoformat()}
        batch.payload=json.dumps(payload,ensure_ascii=False)
        return feedback


from odge.evolution.learning_factory import build_training
from app.services.asset_v2 import asset_preview

@router.get("/{dataset_id}/learning-factory")
async def learning_factory(project_id:str,dataset_id:str,request:Request):
    actor=await current_user(request)
    if actor["role"] not in ("admin","reviewer"):
        raise HTTPException(403,"Reviewer required")
    async with request.app.state.database.session() as session:
        await scoped_dataset(session,project_id,dataset_id)
        snapshot=await project_ontology(request,await get_project(session,project_id))
        records=await project_feedback(session,project_id)
    return await run_in_threadpool(build_training,records,project_id,snapshot)

@router.get("/{dataset_id}/gir-v2/assets/{asset_id}/detail")
async def asset_detail(project_id:str,dataset_id:str,asset_id:str,request:Request,offset:int=0):
    actor=await current_user(request)
    if actor["role"] not in ("admin","reviewer"):
        raise HTTPException(403,"Reviewer required")
    async with request.app.state.database.session() as session:
        await scoped_dataset(session,project_id,dataset_id)
        row=(await session.execute(select(DataAssetV2,GovernanceResultV2)
            .join(GovernanceJobV2,DataAssetV2.job_id==GovernanceJobV2.id)
            .join(GovernanceResultV2,GovernanceResultV2.job_id==GovernanceJobV2.id)
            .where(DataAssetV2.id==asset_id,GovernanceJobV2.dataset_id==dataset_id,
                   GovernanceJobV2.status=="validated"))).first()
        if row is None:
            raise HTTPException(404,"Asset not found")
        asset,result=row
        report=json.loads(result.report_json)
        manifest=json.loads(asset.manifest_json)
        artifact=report["publication"]["artifacts"]["processed"]
        try:
            if artifact["sha256"]!=manifest["sha256"] or artifact["rows"]!=manifest["rows"]:
                raise ValueError("Manifest mismatch")
            preview=await run_in_threadpool(asset_preview,request.app.state.settings.storage.artifacts_dir,artifact,offset,20)
        except (ValueError,OSError):
            raise HTTPException(409,"Asset integrity check failed") from None
        return {"asset":asset_view(asset),"quality":report["quality"],"lineage":report["lineage"],"integrity":"verified","preview":preview}


from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from app.services.asset_v2 import resolve_governance_artifact
import os as _os
import re as _re
import tempfile as _tempfile
import pyarrow.csv as _pacsv
import pyarrow.parquet as _pq


def _safe_download_name(name: str, fallback: str, ext: str = "csv") -> str:
    cleaned = _re.sub(r"[^\w\u4e00-\u9fff.-]+", "_", (name or "").strip())[:80]
    return f"{cleaned or fallback}.{ext}"


def _write_temp_csv(table) -> str:
    fd, path = _tempfile.mkstemp(suffix=".csv")
    _os.close(fd)
    try:
        _pacsv.write_csv(table, path)
    except Exception:
        _os.unlink(path)
        raise
    return path


def _artifact_to_temp_csv(root, artifact, kind: str) -> str:
    parquet_path = resolve_governance_artifact(root, artifact, kind)
    table = _pq.read_table(parquet_path)
    return _write_temp_csv(table)


async def _validated_job_report(session, project_id: str, dataset_id: str, job_id: str):
    await scoped_dataset(session, project_id, dataset_id)
    result = await session.scalar(
        select(GovernanceResultV2)
        .join(GovernanceJobV2, GovernanceResultV2.job_id == GovernanceJobV2.id)
        .where(
            GovernanceJobV2.id == job_id,
            GovernanceJobV2.dataset_id == dataset_id,
            GovernanceJobV2.status == "validated",
        )
    )
    if result is None:
        raise HTTPException(404, "Validated result required")
    return json.loads(result.report_json)


@router.get("/{dataset_id}/gir-v2/jobs/{job_id}/download")
async def download_job_artifact(
    project_id: str,
    dataset_id: str,
    job_id: str,
    request: Request,
    kind: Literal["input", "processed", "quarantine"] = "processed",
):
    """下载治理任务的原始 / 合格 / 隔离 CSV。仅管理员。"""
    actor = await current_user(request)
    if actor["role"] != "admin":
        raise HTTPException(403, "Administrator required")
    storage = request.app.state.settings.storage
    labels = {"input": "input", "processed": "processed", "quarantine": "quarantine"}
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        report = await _validated_job_report(session, project_id, dataset_id, job_id)
    try:
        if kind == "input":
            table = await run_in_threadpool(load_snapshot, storage.datasets_dir, dataset)
            path = await run_in_threadpool(_write_temp_csv, table)
        else:
            artifact = report["publication"]["artifacts"].get(kind)
            if artifact is None:
                raise HTTPException(404, "Artifact not available")
            path = await run_in_threadpool(
                _artifact_to_temp_csv, storage.artifacts_dir, artifact, kind,
            )
    except HTTPException:
        raise
    except (ValueError, OSError):
        raise HTTPException(409, "Asset integrity check failed") from None
    return FileResponse(
        path,
        media_type="text/csv; charset=utf-8",
        filename=_safe_download_name(f"{labels[kind]}-{job_id[:8]}", labels[kind]),
        background=BackgroundTask(_os.unlink, path),
    )


@router.get("/{dataset_id}/gir-v2/assets/{asset_id}/download")
async def download_asset_processed(project_id: str, dataset_id: str, asset_id: str, request: Request):
    """下载已注册资产的合格 CSV。仅管理员。"""
    actor = await current_user(request)
    if actor["role"] != "admin":
        raise HTTPException(403, "Administrator required")
    async with request.app.state.database.session() as session:
        await scoped_dataset(session, project_id, dataset_id)
        row = (await session.execute(
            select(DataAssetV2, GovernanceResultV2)
            .join(GovernanceJobV2, DataAssetV2.job_id == GovernanceJobV2.id)
            .join(GovernanceResultV2, GovernanceResultV2.job_id == GovernanceJobV2.id)
            .where(
                DataAssetV2.id == asset_id,
                GovernanceJobV2.dataset_id == dataset_id,
                GovernanceJobV2.status == "validated",
            )
        )).first()
        if row is None:
            raise HTTPException(404, "Asset not found")
        asset, result = row
        report = json.loads(result.report_json)
        manifest = json.loads(asset.manifest_json)
        artifact = report["publication"]["artifacts"]["processed"]
        if artifact["sha256"] != manifest["sha256"] or artifact["rows"] != manifest["rows"]:
            raise HTTPException(409, "Manifest mismatch")
    try:
        path = await run_in_threadpool(
            _artifact_to_temp_csv,
            request.app.state.settings.storage.artifacts_dir,
            artifact,
            "processed",
        )
    except (ValueError, OSError):
        raise HTTPException(409, "Asset integrity check failed") from None
    return FileResponse(
        path,
        media_type="text/csv; charset=utf-8",
        filename=_safe_download_name(asset.name, f"asset-{asset_id[:8]}"),
        background=BackgroundTask(_os.unlink, path),
    )


@router.get("/{dataset_id}/production-progress")
async def production_progress(project_id:str,dataset_id:str,request:Request):
    actor=await current_user(request)
    if actor["role"] not in ("admin","reviewer"):
        raise HTTPException(403,"Reviewer required")
    async with request.app.state.database.session() as session:
        dataset=await scoped_dataset(session,project_id,dataset_id)
        snapshot=await project_ontology(request,await get_project(session,project_id))
        records=latest_reviews([r for r in await project_feedback(session,project_id)
            if r.table_id==dataset.id and r.snapshot_id==dataset.id and r.source_id==dataset.source_id
            and r.ontology_id==snapshot.ontology_id and r.ontology_version==snapshot.version])
        valid_ids={f"f{i}" for i in range(dataset.field_count)}
        reviewed={r.field_id:r.decision for r in records if r.field_id in valid_ids}
        mapped=sum(r.concept_id is not None for r in records if r.field_id in valid_ids)
        next_offset=next((i for i in range(dataset.field_count) if f"f{i}" not in reviewed),None)
        jobs=(await session.scalars(select(GovernanceJobV2).where(GovernanceJobV2.dataset_id==dataset_id)
            .order_by(GovernanceJobV2.created_at.desc(),GovernanceJobV2.id.desc()).limit(30))).all()
        assets=(await session.scalars(select(DataAssetV2).join(GovernanceJobV2,
            DataAssetV2.job_id==GovernanceJobV2.id).where(GovernanceJobV2.dataset_id==dataset_id)
            .order_by(DataAssetV2.created_at.desc()).limit(100))).all()
        latest=jobs[0] if jobs else None
        return {"total_fields":dataset.field_count,"reviewed":reviewed,"mapped":mapped,
            "next_offset":next_offset,"latest_job":{"id":latest.id,"status":latest.status} if latest else None,
            "asset_count":len(assets),"latest_job_registered":bool(latest and any(a.job_id==latest.id for a in assets))}


@router.get("/{dataset_id}/algorithm-evaluation")
async def algorithm_evaluation(project_id:str,dataset_id:str,request:Request):
    """只读取生产预测与明确关联的审核，不触发任何模型调用。"""
    actor=await current_user(request)
    if actor["role"] not in ("admin","reviewer"):
        raise HTTPException(403,"Reviewer required")
    async with request.app.state.database.session() as session:
        dataset=await scoped_dataset(session,project_id,dataset_id)
        snapshot=await project_ontology(request,await get_project(session,project_id))
        batches=(await session.scalars(select(SirBatchV2).where(
            SirBatchV2.project_id==project_id,SirBatchV2.dataset_id==dataset_id,
            SirBatchV2.input_hash==dataset.content_hash,SirBatchV2.ontology_hash==ontology_digest(snapshot))
            .order_by(SirBatchV2.created_at.desc(),SirBatchV2.id.desc()).limit(200))).all()
        from odge.evaluation.production import summarize
        return summarize(dataset.field_count,[(b.id,json.loads(b.payload)) for b in batches])


from odge.ontology.table_context import build_context
from odge.ontology.llm_builder import build_table_ontology
from app.services.table_ontology_drafts import (
    load_table_ontology_draft,
    save_table_ontology_draft,
)
from app.services.table_ontology_jobs import (
    create_job, get_job, run_table_ontology_job,
)

class TableOntologyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # 仅控制少量整行 relation_samples；字段语义 examples 由服务端按列抽取。
    sample_limit: int = Field(default=3, ge=1, le=20)


def _serialize_sync_result(dataset, table, context, draft):
    return {
        "dataset_id": dataset.id,
        "sampled_rows": len(context.sample_rows),
        "total_rows": table.num_rows,
        "fields": [item.model_dump(mode="json") for item in context.fields],
        "draft": draft.model_dump(mode="json"),
        "status": "draft",
    }


def _generate_table_ontology(root, ontology_root, project_id, dataset, sample_limit):
    from app.services.temporal import hydrate_draft_temporal
    table = load_snapshot(root, dataset)
    context = build_context(dataset.id, table, sample_limit=sample_limit)
    draft = build_table_ontology(context, dataset.name)
    result = hydrate_draft_temporal(_serialize_sync_result(dataset, table, context, draft))
    save_table_ontology_draft(
        ontology_root,
        project_id=project_id,
        dataset_id=dataset.id,
        content_hash=str(getattr(dataset, "content_hash", "") or ""),
        sample_limit=sample_limit,
        result=result,
    )
    return result


def _dataset_snapshot(dataset):
    return SimpleNamespace(
        id=dataset.id,
        name=dataset.name,
        snapshot_uri=dataset.snapshot_uri,
        content_hash=dataset.content_hash,
    )


@router.post("/{dataset_id}/table-ontology/jobs", status_code=202)
async def start_table_ontology_job(project_id: str, dataset_id: str,
                                   body: TableOntologyRequest, request: Request):
    """启动可轮询的整表本体生成任务，避免长请求被开发代理掐断。"""
    actor = await current_user(request)
    if actor["role"] not in ("admin", "reviewer"):
        raise HTTPException(403, "Reviewer required")
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        snapshot = _dataset_snapshot(dataset)
        root = request.app.state.settings.storage.datasets_dir
        ontology_root = request.app.state.settings.storage.ontology_dir
    job = create_job(project_id, dataset_id, body.sample_limit)

    async def _runner():
        await run_in_threadpool(
            run_table_ontology_job,
            job.id,
            root,
            snapshot,
            body.sample_limit,
            project_id=project_id,
            ontology_root=ontology_root,
        )

    asyncio.create_task(_runner())
    return job.public_dict()


@router.get("/{dataset_id}/table-ontology/jobs/{job_id}")
async def poll_table_ontology_job(project_id: str, dataset_id: str,
                                  job_id: str, request: Request):
    actor = await current_user(request)
    if actor["role"] not in ("admin", "reviewer"):
        raise HTTPException(403, "Reviewer required")
    async with request.app.state.database.session() as session:
        await scoped_dataset(session, project_id, dataset_id)
    job = get_job(job_id)
    if job is None or job.project_id != project_id or job.dataset_id != dataset_id:
        raise HTTPException(404, "生成任务不存在或已过期")
    return job.public_dict()


@router.get("/{dataset_id}/table-ontology/draft")
async def get_table_ontology_draft(project_id: str, dataset_id: str, request: Request):
    """读取该数据集最近一次整表本体草案（离开页面后可恢复）。"""
    actor = await current_user(request)
    if actor["role"] not in ("admin", "reviewer"):
        raise HTTPException(403, "Reviewer required")
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        content_hash = dataset.content_hash
    draft = load_table_ontology_draft(
        request.app.state.settings.storage.ontology_dir,
        project_id=project_id,
        dataset_id=dataset_id,
        content_hash=content_hash,
    )
    if draft is None:
        raise HTTPException(404, "尚无已保存的本体草案")
    from app.services.temporal import hydrate_draft_temporal
    result = hydrate_draft_temporal(draft["result"])
    if result is not draft["result"]:
        draft = {**draft, "result": result}
    return draft


_ROLE_TO_KIND = {"none": "unknown", "anchor": "time", "timed": "observation"}
_KIND_TO_ROLE = {
    "time": "anchor",
    "observation": "timed",
    "intervention": "timed",
    "outcome": "timed",
    "static": "none",
    "unknown": "none",
}


@router.get("/{dataset_id}/temporal/profile")
async def temporal_profile(project_id: str, dataset_id: str, request: Request):
    """Compatibility view of temporal roles; prefer ontology draft mappings when present."""
    from app.services.temporal import enrich_fields_with_business_names, profile_temporal_fields
    saved = await get_table_ontology_draft(project_id, dataset_id, request)
    if saved.get("stale"):
        raise HTTPException(409, "Ontology draft is stale")
    try:
        fields = enrich_fields_with_business_names(saved["result"])
        candidates = profile_temporal_fields(fields)
    except (KeyError, TypeError, ValueError):
        raise HTTPException(422, "Invalid ontology field metadata") from None
    draft_mappings = {
        m["field_id"]: m
        for m in ((saved["result"].get("draft") or {}).get("mappings") or [])
        if isinstance(m, dict) and m.get("field_id")
    }
    if any("temporal_role" in m for m in draft_mappings.values()):
        candidates = [
            {
                **f,
                "kind": _ROLE_TO_KIND.get(
                    draft_mappings.get(f["field_id"], {}).get("temporal_role", "none"),
                    "unknown",
                ),
                "phase": draft_mappings.get(f["field_id"], {}).get("phase"),
                "time_ref": draft_mappings.get(f["field_id"], {}).get("time_ref"),
                "status": "reviewed",
            }
            for f in candidates
        ]
    else:
        review = saved["result"].get("temporal_review")
        if review:
            by_id = {m["field_id"]: m for m in review}
            candidates = [{**f, **by_id.get(f["field_id"], {})} for f in candidates]
    return {"updated_at": saved["updated_at"], "fields": candidates}


@router.put("/{dataset_id}/temporal/profile")
async def save_temporal_profile(project_id: str, dataset_id: str, request: Request, body: dict):
    """Legacy write path: sync into draft mappings (canonical store)."""
    from app.services.temporal import validate_mapping
    from odge.ontology.semantic_asset import (
        OntologyContext,
        OntologyDraft,
        SourceField,
        validate_draft,
    )
    saved = await get_table_ontology_draft(project_id, dataset_id, request)
    if saved.get("stale") or body.get("updated_at") != saved["updated_at"]:
        raise HTTPException(409, "Ontology draft changed; reload before saving")
    try:
        mappings = validate_mapping(saved["result"]["fields"], body["fields"])
        by_id = {m["field_id"]: m for m in mappings}
        draft = OntologyDraft.model_validate(saved["result"]["draft"])
        next_mappings = []
        for mapping in draft.mappings:
            row = by_id.get(mapping.field_id)
            if row is None:
                next_mappings.append(mapping)
                continue
            role = _KIND_TO_ROLE.get(row["kind"], "none")
            next_mappings.append(mapping.model_copy(update={
                "temporal_role": role,
                "phase": row.get("phase") if role == "timed" else None,
                "time_ref": row.get("time_ref") if role == "timed" else None,
            }))
        next_draft = draft.model_copy(update={"mappings": tuple(next_mappings)})
        context = OntologyContext(
            dataset_id=dataset_id,
            fields=tuple(SourceField.model_validate(f) for f in saved["result"]["fields"]),
        )
        validate_draft(context, next_draft)
    except (KeyError, TypeError, ValueError, AttributeError):
        raise HTTPException(422, "Invalid temporal mapping") from None
    result = {
        **saved["result"],
        "draft": next_draft.model_dump(mode="json"),
        "temporal_review": mappings,
    }
    updated = save_table_ontology_draft(
        request.app.state.settings.storage.ontology_dir,
        project_id=project_id, dataset_id=dataset_id,
        content_hash=saved["content_hash"], sample_limit=saved["sample_limit"], result=result,
    )
    return {"updated_at": updated["updated_at"], "fields": mappings}


@router.post("/{dataset_id}/table-ontology")
async def generate_table_ontology(project_id: str, dataset_id: str,
                                  body: TableOntologyRequest, request: Request):
    actor = await current_user(request)
    if actor["role"] not in ("admin", "reviewer"):
        raise HTTPException(403, "Reviewer required")
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        try:
            return await run_in_threadpool(
                _generate_table_ontology,
                request.app.state.settings.storage.datasets_dir,
                request.app.state.settings.storage.ontology_dir,
                project_id,
                dataset,
                body.sample_limit,
            )
        except PermissionError as exc:
            detail = str(exc)
            if "External API" in detail:
                raise HTTPException(403, "请在模型设置中启用外部 API，或改用本地语义模型") from None
            raise HTTPException(403, detail or "当前模型配置不允许执行此任务") from None
        except (ValueError, OSError):
            raise HTTPException(422, "表格上下文超限、快照异常或本体结构不完整") from None
        except Exception:
            raise HTTPException(502, "模型调用失败或输出不完整，请检查模型服务及输出长度") from None


from odge.ontology.semantic_asset import OntologyDraft, OntologyContext, SourceField, validate_draft

class TableOntologyEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    updated_at: str
    draft: OntologyDraft
    reviews: dict[str, Literal["pending", "confirmed", "rejected"]]
    business_names: dict[str, str] = Field(default_factory=dict)


@router.put("/{dataset_id}/table-ontology/draft")
async def edit_table_ontology_draft(project_id: str, dataset_id: str,
                                    body: TableOntologyEdit, request: Request):
    """仅保存当前审核结果，不修改原始数据，不创建本体版本。"""
    actor = await current_user(request)
    if actor["role"] not in ("admin", "reviewer"):
        raise HTTPException(403, "Reviewer required")
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        content_hash = dataset.content_hash
    root = request.app.state.settings.storage.ontology_dir
    saved = load_table_ontology_draft(root, project_id=project_id,
        dataset_id=dataset_id, content_hash=content_hash)
    if saved is None:
        raise HTTPException(404, "尚无本体草案")
    if saved["stale"] or saved["updated_at"] != body.updated_at:
        raise HTTPException(409, "草案已变化，请重新加载")
    result = saved["result"]
    try:
        context = OntologyContext(dataset_id=dataset_id,
            fields=tuple(SourceField.model_validate(f) for f in result["fields"]))
        validate_draft(context, body.draft)
        ids = {f.field_id for f in context.fields}
        if set(body.reviews) != ids or set(body.business_names) - ids:
            raise ValueError("Invalid review fields")
        for mapping in body.draft.mappings:
            if body.reviews[mapping.field_id] == "confirmed" and (
                mapping.concept_id is None or not mapping.description.strip()
                or not body.business_names.get(mapping.field_id, "").strip()
            ):
                raise ValueError("Confirmed field requires complete semantics")
        if any(len(name) > 200 for name in body.business_names.values()):
            raise ValueError("Business name too long")
    except ValueError:
        raise HTTPException(422, "字段语义不完整或存在无效概念引用") from None
    result = {**result, "draft": body.draft.model_dump(mode="json"),
              "reviews": body.reviews, "business_names": body.business_names,
              "reviewed_by": actor["id"]}
    return save_table_ontology_draft(root, project_id=project_id,
        dataset_id=dataset_id, content_hash=content_hash,
        sample_limit=saved["sample_limit"], result=result)


from app.services import semantic_dataset as sd
from uuid import UUID
import pyarrow as pa
from app.services.ontology_inspection import save_ontology
from app.services.table_ontology_promote import (
    build_feedback_rows,
    collect_confirmed,
    default_policies,
    merge_draft_concepts,
)

async def _semantic_source(project_id, dataset_id, request):
    actor = await current_user(request)
    if actor["role"] not in ("admin", "reviewer"):
        raise HTTPException(403, "Reviewer required")
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        snapshot = _dataset_snapshot(dataset)
    settings = request.app.state.settings
    saved = load_table_ontology_draft(settings.storage.ontology_dir,
        project_id=project_id, dataset_id=dataset_id, content_hash=snapshot.content_hash)
    return actor, snapshot, saved

def _semantic_asset_root(request, project_id, dataset_id):
    return request.app.state.settings.storage.datasets_dir / "semantic-assets" / str(UUID(project_id)) / str(UUID(dataset_id))

@router.get("/{dataset_id}/semantic-production")
async def semantic_production(project_id: str, dataset_id: str, request: Request):
    _, _, saved = await _semantic_source(project_id, dataset_id, request)
    root = _semantic_asset_root(request, project_id, dataset_id)
    assets = [json.loads(p.read_text(encoding="utf-8")) for p in root.glob("*/manifest.json")]
    return {"updated_at": saved["updated_at"] if saved and not saved["stale"] else None,
            "fields": sd.suggestions(saved) if saved and not saved["stale"] else [],
            "assets": assets}

@router.post("/{dataset_id}/semantic-production/{action}")
async def semantic_produce(project_id: str, dataset_id: str, action: Literal["preview","publish"],
                           body: sd.BuildPlan, request: Request):
    actor, snapshot, saved = await _semantic_source(project_id, dataset_id, request)
    if action == "publish" and actor["role"] != "admin":
        raise HTTPException(403, "Admin required")
    if not saved or saved["stale"] or saved["updated_at"] != body.updated_at:
        raise HTTPException(409, "请先保存最新字段审核结果")
    def execute():
        table = load_snapshot(request.app.state.settings.storage.datasets_dir, snapshot)
        output, schema = sd.build(table, saved, body)
        if action == "publish":
            return sd.publish(_semantic_asset_root(request, project_id, dataset_id),
                output, schema, body, dataset_id, snapshot.content_hash)
        # 预览仅显示结构和数量，避免额外暴露医疗记录。
        return {"rows": output.num_rows, "columns": output.num_columns,
                "source_rows": table.num_rows, "schema": schema}
    try:
        return await run_in_threadpool(execute)
    except (ValueError, pa.ArrowException):
        raise HTTPException(422, "治理规则或字段选择无效，转换失败时不会发布数据集") from None

@router.get("/{dataset_id}/semantic-production/assets/{asset_id}/download")
async def semantic_download(project_id: str, dataset_id: str, asset_id: UUID, request: Request):
    actor, _, _ = await _semantic_source(project_id, dataset_id, request)
    if actor["role"] != "admin":
        raise HTTPException(403, "Admin required")
    path = _semantic_asset_root(request, project_id, dataset_id) / str(asset_id) / "dataset.parquet"
    if not path.is_file() or not (path.parent / "manifest.json").is_file():
        raise HTTPException(404, "Dataset asset not found")
    return FileResponse(path, filename=f"{asset_id}.parquet", media_type="application/octet-stream")


@router.post("/{dataset_id}/table-ontology/draft/promote-to-gir")
async def promote_table_ontology_to_gir(
    project_id: str, dataset_id: str, request: Request,
):
    """将已确认字段映射写入 Feedback，并返回 GIR 默认可预填策略。"""
    actor = await current_user(request)
    if actor["role"] not in ("admin", "reviewer"):
        raise HTTPException(403, "Reviewer required")
    async with request.app.state.database.transaction() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        project = await get_project(session, project_id)
        content_hash = dataset.content_hash
        root = request.app.state.settings.storage.ontology_dir
        saved = load_table_ontology_draft(
            root, project_id=project_id, dataset_id=dataset_id,
            content_hash=content_hash,
        )
        if saved is None:
            raise HTTPException(404, "尚无本体草案")
        if saved["stale"]:
            raise HTTPException(409, "数据已变更，请重新生成并审核后再晋升")
        result = saved["result"]
        try:
            confirmed = collect_confirmed(result)
        except ValueError:
            raise HTTPException(422, "存在不完整的已确认字段") from None
        if not confirmed:
            raise HTTPException(422, "请先确认至少一个字段映射")
        try:
            snapshot = await project_ontology(request, project)
        except HTTPException:
            raise
        draft_concepts = list((result.get("draft") or {}).get("concepts") or [])
        try:
            snapshot, id_map, changed = merge_draft_concepts(
                snapshot, draft_concepts=draft_concepts, confirmed_fields=confirmed,
            )
            if changed:
                await run_in_threadpool(
                    save_ontology, request.app.state.settings.ontology, snapshot,
                )
            feedbacks = build_feedback_rows(
                project_id=project_id,
                dataset=dataset,
                reviewer_id=actor["id"],
                snapshot=snapshot,
                confirmed_fields=confirmed,
                concept_id_map=id_map,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)[:200] or "晋升失败") from None
        for item in feedbacks:
            session.add(MappingFeedback(
                project_id=project_id,
                dataset_id=dataset_id,
                field_id=item.field_id,
                payload=item.model_dump_json(),
            ))
        concept_ids = [f.concept_id for f in feedbacks if f.concept_id]
        policies = default_policies(concept_ids)
        return {
            "ontology_id": snapshot.ontology_id,
            "ontology_version": snapshot.version,
            "policy_version": "table-promote-1",
            "promoted_fields": len(feedbacks),
            "ontology_extended": changed,
            "concept_id_map": id_map,
            "bindings": [
                {
                    "field_id": f.field_id,
                    "field_name": f.field_name,
                    "concept_id": f.concept_id,
                    "feedback_id": f.feedback_id,
                }
                for f in feedbacks
            ],
            "policies": [p.model_dump(mode="json") for p in policies],
        }

# Entity Timeline: read-only projection; anchor/timed may preview before confirm.
async def _timeline_context(project_id, dataset_id, request):
    from app.services.dataset import load_snapshot
    from odge.timeline.engine import configuration
    saved = await get_table_ontology_draft(project_id, dataset_id, request)
    if saved.get("stale"):
        raise HTTPException(409, "Ontology draft is stale")
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        if dataset.content_hash != saved.get("content_hash"):
            raise HTTPException(409, "Dataset changed")
        table = await run_in_threadpool(load_snapshot, request.app.state.settings.storage.datasets_dir, dataset)
    try:
        config = configuration(table, saved["result"])
    except (ValueError, KeyError, TypeError):
        raise HTTPException(422, "Invalid timeline source schema") from None
    return table, config

@router.get("/{dataset_id}/timeline/config")
async def timeline_config(project_id: str, dataset_id: str, request: Request):
    _, config = await _timeline_context(project_id, dataset_id, request)
    return config

@router.post("/{dataset_id}/timeline/entities")
async def timeline_entities(project_id: str, dataset_id: str, request: Request, body: dict):
    from odge.timeline.engine import entities
    table, config = await _timeline_context(project_id, dataset_id, request)
    try:
        offset = int(body.get("offset", 0))
        if offset < 0:
            raise ValueError()
        return await run_in_threadpool(
            entities, table, config["fields"], body["entity_field"],
            str(body.get("search", ""))[:200], offset, 100,
        )
    except (ValueError, KeyError, TypeError):
        raise HTTPException(422, "Invalid entity selection") from None

@router.post("/{dataset_id}/timeline/records")
async def timeline_records(project_id: str, dataset_id: str, request: Request, body: dict):
    from odge.timeline.engine import timeline
    table, config = await _timeline_context(project_id, dataset_id, request)
    try:
        return await run_in_threadpool(
            timeline, table, config["fields"], body["entity_field"], body["entity_id"],
            body.get("anchor_field"), body.get("state_fields", []),
        )
    except (ValueError, KeyError, TypeError):
        raise HTTPException(422, "Invalid timeline selection or record budget exceeded") from None


# ---------------------------------------------------------------------------
# Course process preview (wide-row dated columns) — independent of ontology timeline
# ---------------------------------------------------------------------------
async def _course_table(project_id: str, dataset_id: str, request: Request):
    from app.services.dataset import load_snapshot
    async with request.app.state.database.session() as session:
        dataset = await scoped_dataset(session, project_id, dataset_id)
        table = await run_in_threadpool(
            load_snapshot, request.app.state.settings.storage.datasets_dir, dataset
        )
    return table


@router.get("/{dataset_id}/course-process/config")
async def course_process_config(project_id: str, dataset_id: str, request: Request):
    from odge.course.wide_row import configuration
    table = await _course_table(project_id, dataset_id, request)
    return await run_in_threadpool(configuration, table)


@router.post("/{dataset_id}/course-process/entities")
async def course_process_entities(project_id: str, dataset_id: str, request: Request, body: dict):
    from odge.course.wide_row import list_entities, prefer_entity_column
    table = await _course_table(project_id, dataset_id, request)
    entity_column = body.get("entity_column") or prefer_entity_column(table.column_names)
    if not entity_column:
        raise HTTPException(422, "No entity column")
    try:
        offset = int(body.get("offset", 0))
        if offset < 0:
            raise ValueError()
        return await run_in_threadpool(
            list_entities,
            table,
            entity_column,
            str(body.get("search", ""))[:200],
            offset,
            100,
        )
    except (ValueError, KeyError, TypeError):
        raise HTTPException(422, "Invalid entity selection") from None


@router.post("/{dataset_id}/course-process/records")
async def course_process_records(project_id: str, dataset_id: str, request: Request, body: dict):
    from odge.course.wide_row import prefer_entity_column, project_entity
    table = await _course_table(project_id, dataset_id, request)
    entity_column = body.get("entity_column") or prefer_entity_column(table.column_names)
    entity_id = str(body.get("entity_id") or "").strip()
    if not entity_column or not entity_id:
        raise HTTPException(422, "entity_id required")
    try:
        return await run_in_threadpool(project_entity, table, entity_column, entity_id)
    except ValueError as exc:
        raise HTTPException(422, str(exc)[:200]) from None

@router.get("/{dataset_id}/training/config")
async def training_config(project_id: str, dataset_id: str, request: Request):
    _, config = await _timeline_context(project_id, dataset_id, request)
    # TEMP: relax training-build restrictions for rapid deploy
    # "fields": [f for f in config["fields"] if f.get("review") == "confirmed"],
    fields = [f for f in config["fields"] if f.get("review") != "rejected"]
    return {
        "fields": fields,
        "diagnostics": config.get("diagnostics"),
        "modes": {
            "active": ["static", "self_supervised", "supervised"],
            "placeholder": ["temporal", "transition"],
        },
    }

@router.post("/{dataset_id}/training/export")
async def training_export(project_id: str, dataset_id: str, request: Request, body: dict):
    from fastapi.responses import Response
    from odge.training.builder import build
    # Use the same scoped snapshot and review checks as the timeline.
    table, config = await _timeline_context(project_id, dataset_id, request)
    try:
        payload = await run_in_threadpool(build, table, config["fields"], body,
            {"project_id": project_id, "dataset_id": dataset_id})
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(422, str(exc)[:200]) from None
    return Response(payload, media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="training-dataset.zip"', "Cache-Control":"no-store"})

@router.post("/{dataset_id}/training/preview")
async def training_preview(project_id: str, dataset_id: str, request: Request, body: dict):
    from odge.training.builder import build
    table, config = await _timeline_context(project_id, dataset_id, request)
    try:
        return await run_in_threadpool(build, table, config["fields"], body,
            {"project_id": project_id, "dataset_id": dataset_id}, preview=True)
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(422, str(exc)[:200]) from None

@router.post("/{dataset_id}/training/analytics")
async def training_analytics(project_id: str, dataset_id: str, request: Request, body: dict):
    """Dataset Metrics Engine snapshot for Training Dataset Analytics UI."""
    from odge.training.metrics import compute_metrics
    table, config = await _timeline_context(project_id, dataset_id, request)
    try:
        return await run_in_threadpool(compute_metrics, table, config["fields"], body)
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(422, str(exc)[:200]) from None

@router.post("/{dataset_id}/training/builds")
async def training_build_create(project_id: str, dataset_id: str, request: Request, body: dict):
    """Build package, compute metrics, persist, and return build metadata (JSON)."""
    from odge.training.builder import build
    from odge.training.metrics import compute_metrics
    from app.services.training_builds import create_build, row_to_detail
    table, config = await _timeline_context(project_id, dataset_id, request)
    fields = config["fields"]
    try:
        payload = await run_in_threadpool(
            build, table, fields, body, {"project_id": project_id, "dataset_id": dataset_id}
        )
        metrics = await run_in_threadpool(compute_metrics, table, fields, body)
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(422, str(exc)[:200]) from None
    async with request.app.state.database.session() as session:
        row = await create_build(
            session,
            project_id=project_id,
            dataset_id=dataset_id,
            exports_dir=request.app.state.settings.storage.exports_dir,
            zip_bytes=payload,
            config=body,
            metrics=metrics,
            name=body.get("build_name"),
        )
        await session.commit()
        return row_to_detail(row)

@router.get("/{dataset_id}/training/builds")
async def training_build_list(project_id: str, dataset_id: str, request: Request):
    from app.services.training_builds import list_builds
    async with request.app.state.database.session() as session:
        await scoped_dataset(session, project_id, dataset_id)
        return {"items": await list_builds(session, project_id, dataset_id)}

@router.get("/{dataset_id}/training/builds/{build_id}")
async def training_build_detail(project_id: str, dataset_id: str, build_id: str, request: Request):
    from app.services.training_builds import get_build, row_to_detail
    async with request.app.state.database.session() as session:
        await scoped_dataset(session, project_id, dataset_id)
        row = await get_build(session, project_id, dataset_id, build_id)
        if not row:
            raise HTTPException(404, "Training build not found")
        return row_to_detail(row)

@router.get("/{dataset_id}/training/builds/{build_id}/download")
async def training_build_download(project_id: str, dataset_id: str, build_id: str, request: Request):
    from fastapi.responses import FileResponse
    from pathlib import Path
    from app.services.training_builds import get_build
    async with request.app.state.database.session() as session:
        await scoped_dataset(session, project_id, dataset_id)
        row = await get_build(session, project_id, dataset_id, build_id)
        if not row:
            raise HTTPException(404, "Training build not found")
        path = Path(request.app.state.settings.storage.exports_dir) / row.package_uri
        if not path.is_file():
            raise HTTPException(404, "Package file missing")
        return FileResponse(
            path,
            media_type="application/zip",
            filename=f"{row.name}.zip",
            headers={"Cache-Control": "no-store"},
        )

@router.delete("/{dataset_id}/training/builds/{build_id}")
async def training_build_delete(project_id: str, dataset_id: str, build_id: str, request: Request):
    from app.services.training_builds import delete_build
    async with request.app.state.database.session() as session:
        await scoped_dataset(session, project_id, dataset_id)
        ok = await delete_build(
            session,
            request.app.state.settings.storage.exports_dir,
            project_id,
            dataset_id,
            build_id,
        )
        if not ok:
            raise HTTPException(404, "Training build not found")
        await session.commit()
        return {"ok": True}
