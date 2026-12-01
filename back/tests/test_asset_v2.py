import hashlib
import pytest
import pyarrow as pa
import pyarrow.parquet as pq
from app.services.asset_v2 import (
    artifact_rows_preview,
    asset_schema,
    resolve_governance_artifact,
    table_rows_preview,
)

def test_asset_integrity(tmp_path):
    uri="governance/"+ "a"*32 +"/processed.parquet"
    path=tmp_path/uri
    path.parent.mkdir(parents=True)
    pq.write_table(pa.table({"value":[1,2]}),path)
    artifact={"uri":uri,"rows":2,"sha256":hashlib.sha256(path.read_bytes()).hexdigest()}
    assert asset_schema(tmp_path,artifact)[0]["name"]=="value"
    with pytest.raises(ValueError):
        asset_schema(tmp_path,{**artifact,"rows":3})
    with pytest.raises(ValueError):
        asset_schema(tmp_path,{**artifact,"sha256":"0"*64})
    with pytest.raises(ValueError):
        asset_schema(tmp_path,{**artifact,"uri":uri.replace("processed","quarantine")})


def test_quarantine_artifact_preview(tmp_path):
    uri = "governance/" + "b" * 32 + "/quarantine.parquet"
    path = tmp_path / uri
    path.parent.mkdir(parents=True)
    pq.write_table(pa.table({"id": ["a", "b"], "sex": ["X", "Y"]}), path)
    artifact = {
        "uri": uri,
        "rows": 2,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    assert resolve_governance_artifact(tmp_path, artifact, "quarantine").name == "quarantine.parquet"
    preview = artifact_rows_preview(tmp_path, artifact, "quarantine", offset=0, limit=10)
    assert preview["total"] == 2
    assert preview["masked"] is False
    assert preview["rows"][0]["sex"] == "X"


def test_table_rows_preview_slice():
    table = pa.table({"n": list(range(5))})
    preview = table_rows_preview(table, offset=2, limit=2)
    assert preview["rows"] == [{"n": 2}, {"n": 3}]
    assert preview["total"] == 5
