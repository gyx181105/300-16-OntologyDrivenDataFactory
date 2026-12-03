import io
import zipfile
import json
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from odge.training.builder import build

def fixture():
    table=pa.table({"id":["a","b","c","d"],"x":[1,None,3,4],"y":[0,1,0,1]})
    fields=[dict(field_id=f"f{i}",ordinal=i,name=n,label=n,role="none",review="confirmed") for i,n in enumerate(table.column_names)]
    config=dict(mode="supervised",entity_field="f0",features=["f1"],label="f2",label_definition="observed outcome",baseline_confirmed=True)
    return table,fields,config

def test_disjoint_export():
    t,f,c=fixture()
    with zipfile.ZipFile(io.BytesIO(build(t,f,c,{}))) as z:
        sets=[]
        for name in ("train","validation","test"):
            out=pq.read_table(io.BytesIO(z.read(name+".parquet")))
            assert "f0" not in out.column_names
            assert "f1_observed" in out.column_names
            sets.append(set(out["sample_id"].to_pylist()))
        assert len(set.union(*sets))==sum(map(len,sets))==3
        assert json.loads(z.read("quality_report.json"))["excluded"]["all_features_missing"]==1

def test_reject_label_leakage():
    t,f,c=fixture()
    c["features"].append("f2")
    with pytest.raises(ValueError): build(t,f,c,{})

def test_reject_unconfirmed():
    t,f,c=fixture()
    f[1]["review"]="pending"
    with pytest.raises(ValueError): build(t,f,c,{})

def test_preview_matches_export():
    t,f,c=fixture()
    report=build(t,f,c,{},preview=True)
    assert report["ready"]
    with zipfile.ZipFile(io.BytesIO(build(t,f,c,{}))) as z:
        assert report["counts"]==json.loads(z.read("manifest.json"))["counts"]

def test_preview_duplicate_entity():
    t,f,c=fixture()
    t=pa.concat_tables([t,t.slice(0,1)])
    report=build(t,f,c,{},preview=True)
    assert not report["ready"]
    assert report["duplicate_entities"]==1
    with pytest.raises(ValueError): build(t,f,c,{})
