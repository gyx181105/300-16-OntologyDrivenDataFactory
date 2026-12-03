"""Persist training dataset packages and metrics snapshots on disk + SQLite."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select

from app.models.training_build import TrainingDatasetBuild


def builds_root(exports_dir: Path) -> Path:
    return Path(exports_dir) / "training-builds"


def package_path(exports_dir: Path, project_id: str, dataset_id: str, build_id: str) -> Path:
    return builds_root(exports_dir) / project_id / dataset_id / build_id / "package.zip"


def write_package(exports_dir: Path, project_id: str, dataset_id: str, build_id: str, payload: bytes) -> Path:
    path = package_path(exports_dir, project_id, dataset_id, build_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return path


def summarize_from_metrics(metrics: dict, config: dict) -> dict:
    overview = metrics.get("overview") or {}
    return {
        "mode": config.get("mode"),
        "source_records": overview.get("source_records"),
        "valid_samples": overview.get("valid_samples"),
        "unique_entities": overview.get("unique_entities"),
        "feature_count": overview.get("feature_count"),
        "completeness": overview.get("completeness"),
        "conversion_rate": overview.get("conversion_rate"),
        "split_counts": overview.get("split_counts"),
        "train_percent": overview.get("train_percent"),
        "entity_field": config.get("entity_field"),
        "label": config.get("label"),
        "features": config.get("features") or [],
    }


async def create_build(
    session,
    *,
    project_id: str,
    dataset_id: str,
    exports_dir: Path,
    zip_bytes: bytes,
    config: dict,
    metrics: dict,
    name: str | None = None,
) -> TrainingDatasetBuild:
    build_id = str(uuid4())
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    mode = str(config.get("mode") or "static")
    display = (name or "").strip() or f"{mode}-{stamp}"
    path = write_package(exports_dir, project_id, dataset_id, build_id, zip_bytes)
    relative = str(path.relative_to(Path(exports_dir)))
    summary = summarize_from_metrics(metrics, config)
    row = TrainingDatasetBuild(
        id=build_id,
        project_id=project_id,
        dataset_id=dataset_id,
        name=display[:200],
        mode=mode,
        status="ready",
        package_uri=relative,
        package_bytes=len(zip_bytes),
        config_json=json.dumps(config, ensure_ascii=False),
        summary_json=json.dumps(summary, ensure_ascii=False),
        metrics_json=json.dumps(metrics, ensure_ascii=False),
        error_message=None,
    )
    session.add(row)
    await session.flush()
    return row


def row_to_list_item(row: TrainingDatasetBuild) -> dict:
    summary = json.loads(row.summary_json or "{}")
    return {
        "id": row.id,
        "name": row.name,
        "mode": row.mode,
        "status": row.status,
        "package_bytes": row.package_bytes,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "summary": summary,
        "error_message": row.error_message,
    }


def row_to_detail(row: TrainingDatasetBuild) -> dict:
    return {
        **row_to_list_item(row),
        "config": json.loads(row.config_json or "{}"),
        "metrics": json.loads(row.metrics_json or "{}"),
        "package_uri": row.package_uri,
    }


async def list_builds(session, project_id: str, dataset_id: str, limit: int = 50) -> list[dict]:
    rows = (
        await session.scalars(
            select(TrainingDatasetBuild)
            .where(
                TrainingDatasetBuild.project_id == project_id,
                TrainingDatasetBuild.dataset_id == dataset_id,
            )
            .order_by(TrainingDatasetBuild.created_at.desc())
            .limit(limit)
        )
    ).all()
    return [row_to_list_item(r) for r in rows]


async def get_build(session, project_id: str, dataset_id: str, build_id: str) -> TrainingDatasetBuild | None:
    return await session.scalar(
        select(TrainingDatasetBuild).where(
            TrainingDatasetBuild.id == build_id,
            TrainingDatasetBuild.project_id == project_id,
            TrainingDatasetBuild.dataset_id == dataset_id,
        )
    )


async def delete_build(session, exports_dir: Path, project_id: str, dataset_id: str, build_id: str) -> bool:
    row = await get_build(session, project_id, dataset_id, build_id)
    if not row:
        return False
    path = Path(exports_dir) / row.package_uri
    await session.delete(row)
    await session.flush()
    try:
        if path.is_file():
            path.unlink()
        parent = path.parent
        if parent.is_dir() and not any(parent.iterdir()):
            parent.rmdir()
    except OSError:
        pass
    return True
