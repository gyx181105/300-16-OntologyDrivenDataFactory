import hashlib
import pytest
import pyarrow as pa
import pyarrow.parquet as pq
from app.services.asset_v2 import asset_schema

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
