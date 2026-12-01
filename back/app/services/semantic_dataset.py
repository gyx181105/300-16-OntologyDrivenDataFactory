"""最小数据集生产闭环：只执行用户明确选择的操作，保留原始快照。"""
import json
import uuid
from pathlib import Path
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

class ColumnPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field_id: str
    operation: Literal["keep", "trim", "integer", "decimal", "date", "redact"] = "keep"

class BuildPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200)
    updated_at: str
    columns: list[ColumnPlan] = Field(min_length=1)
    drop_empty_field: str | None = None

def suggestions(saved):
    result = saved["result"]
    mappings = {m["field_id"]: m for m in result["draft"]["mappings"]}
    output = []
    for f in result["fields"]:
        fid = f["field_id"]
        if result.get("reviews", {}).get(fid) != "confirmed":
            continue
        m = mappings[fid]
        name = result.get("business_names", {}).get(fid) or m.get("business_name")
        if not name or not m.get("concept_id"):
            continue
        kind = f["physical_type"]
        op = {"integer":"integer", "decimal":"decimal", "date":"date"}.get(kind, "keep")
        output.append({"field_id":fid,"name":f["name"],"business_name":name,
                       "description":m["description"],"suggested":op})
    return output

def build(table, saved, plan):
    allowed = {f["field_id"]: f for f in suggestions(saved)}
    ids = [c.field_id for c in plan.columns]
    if len(set(ids)) != len(ids) or not set(ids) <= allowed.keys():
        raise ValueError("仅允许选择已确认字段，且不可重复")
    if plan.drop_empty_field is not None:
        if plan.drop_empty_field not in ids:
            raise ValueError("筛选字段必须属于输出字段")
        source = table[allowed[plan.drop_empty_field]["name"]]
        mask = pc.fill_null(pc.not_equal(pc.utf8_trim_whitespace(pc.cast(source, pa.string())), ""), False)
        table = table.filter(mask)
    arrays, names, schema = [], [], []
    for c in plan.columns:
        f = allowed[c.field_id]
        a = table[f["name"]]
        if c.operation == "trim":
            a = pc.utf8_trim_whitespace(pc.cast(a, pa.string()))
        elif c.operation in ("integer","decimal","date"):
            a = pc.utf8_trim_whitespace(pc.cast(a, pa.string()))
            a = pc.if_else(pc.equal(a, ""), pa.scalar(None, pa.string()), a)
            a = pc.cast(a, {"integer":pa.int64(), "decimal":pa.float64(), "date":pa.date32()}[c.operation], safe=True)
        elif c.operation == "redact":
            a = pc.if_else(pc.is_null(a), pa.scalar(None, pa.string()), "***")
        arrays.append(a)
        names.append(f["name"])
        schema.append({**f,"operation":c.operation,"output_type":str(a.type)})
    return pa.Table.from_arrays(arrays, names=names), schema

def publish(root: Path, table, schema, plan, source_id, source_hash):
    asset_id = str(uuid.uuid4())
    folder = root / asset_id
    folder.mkdir(parents=True, exist_ok=False)
    try:
        pq.write_table(table, folder / "dataset.parquet")
        meta = {"id":asset_id,"name":plan.name,"rows":table.num_rows,"columns":table.num_columns,
                "source_dataset_id":source_id,"source_hash":source_hash,
                "ontology_updated_at":plan.updated_at,"schema":schema,
                "filter":plan.drop_empty_field}
        (folder / "manifest.json").write_text(json.dumps(meta,ensure_ascii=False),encoding="utf-8")
        return meta
    except Exception:
        import shutil
        shutil.rmtree(folder)
        raise
