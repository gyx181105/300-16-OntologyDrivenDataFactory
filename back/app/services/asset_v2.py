"""只注册合格产物；不复制文件，不发布隔离数据。"""
import hashlib
import re
from pathlib import Path
import pyarrow as pa
import pyarrow.parquet as pq

_ARTIFACT_KINDS = ("processed", "quarantine")


def resolve_governance_artifact(root: Path, artifact: dict, kind: str = "processed") -> Path:
    """校验治理产物路径与摘要，返回本地 Parquet 绝对路径。"""
    if kind not in _ARTIFACT_KINDS:
        raise ValueError("Invalid artifact kind")
    uri = artifact["uri"]
    if not re.fullmatch(rf"governance/[a-f0-9]{{32}}/{kind}\.parquet", uri):
        raise ValueError("Invalid asset URI")
    root = root.resolve()
    path = (root / uri).resolve()
    if not path.is_relative_to(root) or path.stat().st_size > 256 * 1024**2:
        raise ValueError("Invalid asset path or size")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != artifact["sha256"]:
        raise ValueError("Asset digest mismatch")
    parquet = pq.ParquetFile(path)
    if parquet.metadata.num_rows != artifact["rows"]:
        raise ValueError("Asset row count mismatch")
    return path


def resolve_processed(root: Path, artifact: dict) -> Path:
    """校验合格产物路径与摘要，返回本地 Parquet 绝对路径。"""
    return resolve_governance_artifact(root, artifact, "processed")


def verify_asset(root: Path, artifact: dict):
    return pq.ParquetFile(resolve_processed(root, artifact))


def asset_schema(root, artifact):
    parquet = verify_asset(root, artifact)
    return [
        {"name": f.name, "type": str(f.type), "nullable": f.nullable}
        for f in parquet.schema_arrow
    ]


def _json_cell(value):
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, bytes):
        return "[binary]"
    return str(value)


def table_rows_preview(table: pa.Table, offset=0, limit=20, *, mask=False, max_columns=40):
    """从 Arrow 表切片预览行；mask=True 时仅暴露空值状态。"""
    if offset < 0 or not 1 <= limit <= 50:
        raise ValueError("Invalid preview window")
    columns = list(table.column_names[:max_columns])
    total = table.num_rows
    if offset >= total:
        return {
            "columns": columns,
            "rows": [],
            "offset": offset,
            "total": total,
            "masked": mask,
        }
    window = table.slice(offset, min(limit, total - offset)).select(columns)
    rows = []
    for row in window.to_pylist():
        if mask:
            rows.append({k: None if v is None else "[REDACTED]" for k, v in row.items()})
        else:
            rows.append({k: _json_cell(v) for k, v in row.items()})
    return {
        "columns": columns,
        "rows": rows,
        "offset": offset,
        "total": total,
        "masked": mask,
    }


def asset_preview(root, artifact, offset=0, limit=20):
    """默认仅返回空值状态，不暴露患者原始值。"""
    if offset < 0 or not 1 <= limit <= 50:
        raise ValueError("Invalid preview window")
    parquet = verify_asset(root, artifact)
    columns = parquet.schema_arrow.names[:20]
    rows = []
    cursor = 0
    for batch in parquet.iter_batches(batch_size=128, columns=columns):
        end = cursor + batch.num_rows
        if end > offset:
            start = max(0, offset - cursor)
            for row in batch.slice(start, limit - len(rows)).to_pylist():
                rows.append({k: None if v is None else "[REDACTED]" for k, v in row.items()})
        cursor = end
        if len(rows) >= limit:
            break
    return {
        "columns": columns,
        "rows": rows,
        "offset": offset,
        "total": artifact["rows"],
        "masked": True,
    }


def artifact_rows_preview(root, artifact, kind: str, offset=0, limit=20, *, mask=False):
    """治理产物行预览（合格 / 隔离）。"""
    path = resolve_governance_artifact(root, artifact, kind)
    table = pq.read_table(path)
    if table.num_rows != artifact["rows"]:
        raise ValueError("Asset row count mismatch")
    return table_rows_preview(table, offset, limit, mask=mask)
