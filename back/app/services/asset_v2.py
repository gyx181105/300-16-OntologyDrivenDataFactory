"""只注册合格产物；不复制文件，不发布隔离数据。"""
import hashlib
import re
from pathlib import Path
import pyarrow.parquet as pq

def verify_asset(root: Path, artifact: dict):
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
    return parquet

def asset_schema(root, artifact):
    parquet = verify_asset(root, artifact)
    return [{"name":f.name,"type":str(f.type),"nullable":f.nullable} for f in parquet.schema_arrow]
