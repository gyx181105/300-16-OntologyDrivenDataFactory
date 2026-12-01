"""只注册合格产物；不复制文件，不发布隔离数据。"""
import hashlib
import re
from pathlib import Path
import pyarrow.parquet as pq

def resolve_processed(root: Path, artifact: dict) -> Path:
    """校验合格产物路径与摘要，返回本地 Parquet 绝对路径。"""
    uri = artifact["uri"]
    if not re.fullmatch(r"governance/[a-f0-9]{32}/processed\.parquet", uri):
        raise ValueError("Invalid asset URI")
    root = root.resolve()
    path = (root / uri).resolve()
    if not path.is_relative_to(root) or path.stat().st_size > 256*1024**2:
        raise ValueError("Invalid asset path or size")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != artifact["sha256"]:
        raise ValueError("Asset digest mismatch")
    parquet = pq.ParquetFile(path)
    if parquet.metadata.num_rows != artifact["rows"]:
        raise ValueError("Asset row count mismatch")
    return path

def verify_asset(root: Path, artifact: dict):
    return pq.ParquetFile(resolve_processed(root, artifact))

def asset_schema(root, artifact):
    parquet = verify_asset(root, artifact)
    return [{"name":f.name,"type":str(f.type),"nullable":f.nullable} for f in parquet.schema_arrow]


def asset_preview(root, artifact, offset=0, limit=20):
    """默认仅返回空值状态，不暴露患者原始值。"""
    if offset<0 or not 1<=limit<=50:
        raise ValueError("Invalid preview window")
    parquet=verify_asset(root,artifact)
    columns=parquet.schema_arrow.names[:20]
    rows=[]
    cursor=0
    for batch in parquet.iter_batches(batch_size=128,columns=columns):
        end=cursor+batch.num_rows
        if end>offset:
            start=max(0,offset-cursor)
            for row in batch.slice(start,limit-len(rows)).to_pylist():
                rows.append({k:None if v is None else "[REDACTED]" for k,v in row.items()})
        cursor=end
        if len(rows)>=limit:
            break
    return {"columns":columns,"rows":rows,"offset":offset,"total":artifact["rows"],"masked":True}
