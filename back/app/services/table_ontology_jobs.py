"""整表本体生成任务：进程内状态 + 可轮询阶段进度。"""
from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any, Callable

from pathlib import Path

from app.services.dataset import load_snapshot
from app.services.table_ontology_drafts import save_table_ontology_draft
from odge.ontology.llm_builder import build_table_ontology
from odge.ontology.table_context import build_context

STAGES: tuple[tuple[str, str], ...] = (
    ("load_snapshot", "读取本地数据快照"),
    ("sample_context", "按字段抽取代表值"),
    ("call_model", "调用语义模型生成本体"),
    ("validate_draft", "校验结构并组装草案"),
    ("done", "生成完成"),
)

_STAGE_INDEX = {key: index for index, (key, _) in enumerate(STAGES)}
_TTL_SECONDS = 3600
_lock = threading.Lock()
_jobs: dict[str, "OntologyJob"] = {}


@dataclass
class OntologyJob:
    id: str
    project_id: str
    dataset_id: str
    sample_limit: int
    status: str = "queued"  # queued | running | succeeded | failed
    stage: str = "load_snapshot"
    message: str = STAGES[0][1]
    detail: str = ""
    error: str | None = None
    result: dict[str, Any] | None = None
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def public_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.id,
            "project_id": self.project_id,
            "dataset_id": self.dataset_id,
            "sample_limit": self.sample_limit,
            "status": self.status,
            "stage": self.stage,
            "stage_index": _STAGE_INDEX.get(self.stage, 0),
            "stage_count": len(STAGES),
            "message": self.message,
            "detail": self.detail,
            "error": self.error,
            "result": self.result,
            "stages": [{"id": key, "label": label} for key, label in STAGES],
            "elapsed_seconds": round(max(0.0, time.time() - self.created_at), 2),
        }


def _purge_locked(now: float) -> None:
    expired = [job_id for job_id, job in _jobs.items()
               if now - job.updated_at > _TTL_SECONDS]
    for job_id in expired:
        _jobs.pop(job_id, None)


def create_job(project_id: str, dataset_id: str, sample_limit: int) -> OntologyJob:
    now = time.time()
    job = OntologyJob(
        id=str(uuid.uuid4()),
        project_id=project_id,
        dataset_id=dataset_id,
        sample_limit=sample_limit,
        created_at=now,
        updated_at=now,
    )
    with _lock:
        _purge_locked(now)
        _jobs[job.id] = job
    return job


def get_job(job_id: str) -> OntologyJob | None:
    with _lock:
        return _jobs.get(job_id)


def _update(job_id: str, **changes: Any) -> None:
    with _lock:
        job = _jobs.get(job_id)
        if job is None:
            return
        for key, value in changes.items():
            setattr(job, key, value)
        job.updated_at = time.time()


def _serialize_result(payload: dict[str, Any]) -> dict[str, Any]:
    fields = payload["fields"]
    draft = payload["draft"]
    return {
        "dataset_id": payload["dataset_id"],
        "sampled_rows": payload["sampled_rows"],
        "total_rows": payload["total_rows"],
        "fields": [item.model_dump(mode="json") for item in fields],
        "draft": draft.model_dump(mode="json"),
        "status": payload["status"],
    }


def _fail(job_id: str, message: str) -> None:
    _update(job_id, status="failed", error=message, message=message, detail="")


def run_table_ontology_job(
    job_id: str,
    root,
    dataset: SimpleNamespace,
    sample_limit: int,
    *,
    project_id: str | None = None,
    ontology_root: Path | None = None,
    progress: Callable[[str, str, str], None] | None = None,
) -> None:
    """在工作线程中执行；通过 progress(stage, message, detail) 推送阶段。"""

    def emit(stage: str, message: str, detail: str = "") -> None:
        _update(job_id, status="running", stage=stage, message=message, detail=detail)
        if progress is not None:
            progress(stage, message, detail)

    try:
        emit("load_snapshot", "读取本地数据快照")
        table = load_snapshot(root, dataset)

        emit(
            "sample_context",
            "按字段抽取代表值",
            f"{table.num_columns} 个字段 · 关联行 {sample_limit}",
        )
        context = build_context(dataset.id, table, sample_limit=sample_limit)

        field_count = len(context.fields)
        example_fields = sum(1 for field in context.fields if field.examples)
        emit(
            "call_model",
            "调用语义模型生成本体",
            f"{field_count} 个字段 · {example_fields} 个有示例 · 关联行 {len(context.sample_rows)}",
        )

        def on_chunk(batch: int, total: int, size: int) -> None:
            emit(
                "call_model",
                "调用语义模型生成本体",
                f"字段批次 {batch}/{total} · 本批 {size} 个字段 / 共 {field_count} 个",
            )

        draft = build_table_ontology(context, dataset.name, on_chunk=on_chunk)

        emit(
            "validate_draft",
            "校验结构并组装草案",
            f"{len(draft.concepts)} 个概念 · {len(draft.mappings)} 条映射",
        )
        from app.services.temporal import hydrate_draft_temporal
        result = hydrate_draft_temporal(_serialize_result({
            "dataset_id": dataset.id,
            "sampled_rows": len(context.sample_rows),
            "total_rows": table.num_rows,
            "fields": context.fields,
            "draft": draft,
            "status": "draft",
        }))
        if ontology_root is not None and project_id:
            save_table_ontology_draft(
                ontology_root,
                project_id=project_id,
                dataset_id=dataset.id,
                content_hash=str(getattr(dataset, "content_hash", "") or ""),
                sample_limit=sample_limit,
                result=result,
            )
        _update(
            job_id,
            status="succeeded",
            stage="done",
            message="生成完成",
            detail=f"概念 {len(draft.concepts)} · 映射 {len(draft.mappings)}",
            result=result,
            error=None,
        )
    except PermissionError as exc:
        detail = str(exc).strip()
        if "External API" in detail:
            _fail(job_id, "请在模型设置中启用外部 API，或改用本地语义模型")
        else:
            _fail(job_id, detail or "当前模型配置不允许执行此任务")
    except (ValueError, OSError) as exc:
        detail = str(exc).strip()
        if "empty field mappings" in detail:
            _fail(job_id, "模型返回空映射，请检查本地模型服务或减小抽样后重试")
        elif "exactly once" in detail:
            _fail(
                job_id,
                "模型未覆盖全部字段映射，已按宽表分批重试仍失败，请减小抽样或检查模型输出长度",
            )
        elif "exceeds character budget" in detail:
            _fail(job_id, "表格上下文超限，请减小抽样行数后重试")
        else:
            # 保留真实原因，避免笼统提示掩盖 DeepSeek/校验失败
            short = detail[:180] if detail else "未知错误"
            _fail(job_id, f"生成本体失败：{short}")
    except Exception as exc:
        detail = str(exc).strip()[:180]
        _fail(
            job_id,
            f"模型调用失败或输出不完整：{detail}"
            if detail
            else "模型调用失败或输出不完整，请检查模型服务及输出长度",
        )
