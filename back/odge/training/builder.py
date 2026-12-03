"""Deterministic, entity-disjoint tabular export. No fitted preprocessing."""
import hashlib
import io
import json
import math
import zipfile
from collections import Counter
import pyarrow as pa
import pyarrow.parquet as pq

def build(table, fields, config, provenance, *, preview=False):
    allowed = {f["field_id"]: f for f in fields if f.get("review") == "confirmed"}
    entity = config.get("entity_field")
    features = config.get("features")
    label = config.get("label")
    mode = config.get("mode")
    if mode not in ("static", "self_supervised", "supervised"):
        raise ValueError("Unsupported task")
    if not isinstance(features, list) or not features or not all(isinstance(f,str) for f in features):
        raise ValueError("Select feature fields")
    if len(set(features)) != len(features) or entity in features or label in features:
        raise ValueError("Identifier, features and label must be distinct")
    if mode == "supervised" and not label or mode != "supervised" and label is not None:
        raise ValueError("Invalid label selection")
    ids = [entity, *features] + ([label] if label else [])
    if any(f not in allowed for f in ids):
        raise ValueError("Only confirmed fields may be exported")
    if any(allowed[f]["role"] == "anchor" for f in features):
        raise ValueError("Date anchors are not baseline features")
    if config.get("baseline_confirmed") is not True:
        raise ValueError("Confirm feature availability and exclusion of identifiers/outcomes")
    if mode == "supervised" and not str(config.get("label_definition") or "").strip():
        raise ValueError("Define label and prediction window")
    ratio = config.get("train_percent",70)
    if type(ratio) is not int or not 50 <= ratio <= 90:
        raise ValueError("Invalid split ratio")
    if table.num_rows * len(ids) > 10_000_000:
        raise ValueError("Export exceeds cell budget")
    cols = {f: table.column(allowed[f]["ordinal"]).to_pylist() for f in ids}
    def present(v):
        return v is not None and bool(str(v).strip()) and not (isinstance(v,float) and not math.isfinite(v))
    groups = {}
    dropped = Counter()
    for i,key in enumerate(cols[entity]):
        if not present(key):
            dropped["missing_entity"] += 1
            continue
        if label and not present(cols[label][i]):
            dropped["missing_label"] += 1
            continue
        if not any(present(cols[f][i]) for f in features):
            dropped["all_features_missing"] += 1
            continue
        groups.setdefault(str(key), []).append(i)
    duplicates = sum(len(rows) > 1 for rows in groups.values())
    if preview and (duplicates or len(groups) < 3):
        return {"ready": False, "source_rows": table.num_rows, "eligible_entities": len(groups), "duplicate_entities": duplicates, "excluded": dict(dropped), "counts": {}, "missing_by_feature": {}}
    if len(groups) < 3:
        raise ValueError("At least three eligible entities required")
    # A baseline export must not silently choose among multiple snapshots.
    if any(len(rows) != 1 for rows in groups.values()):
        raise ValueError("Multiple rows per entity: resolve baseline snapshot before export")
    keys = sorted(groups, key=lambda k: (hashlib.sha256(("odge-v1:"+k).encode()).digest(), k))
    n = len(keys)
    a = min(n-2,max(1,n*ratio//100))
    b = min(n-1,a+max(1,(n-a)//2))
    splits = {"train":keys[:a],"validation":keys[a:b],"test":keys[b:]}
    dictionary = [{"column":f,"source_name":allowed[f]["name"],"label":allowed[f]["label"],
                   "concept_id":allowed[f].get("concept_id"),"type":str(table.column(allowed[f]["ordinal"]).type)}
                  for f in features+([label] if label else [])]
    manifest = {"version":"1","mode":mode,"provenance":provenance,"config":config,
                "split_algorithm":"sha256-ranked-entity-v1","counts":{k:len(v) for k,v in splits.items()},
                "preprocessing":"none; fit transforms on train only"}
    report = {"source_rows":table.num_rows,"eligible_entities":n,"excluded":dict(dropped),"missing_by_feature":{f:sum(not present(cols[f][groups[k][0]]) for k in keys) for f in features}}
    if preview:
        return {**report, "ready": True, "duplicate_entities": 0, "counts": manifest["counts"]}
    sample_ids = {k:i for i,k in enumerate(keys)}
    output = io.BytesIO()
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as z:
        for name, members in splits.items():
            indices = pa.array([groups[k][0] for k in members],type=pa.int64())
            arrays = [pa.array([sample_ids[k] for k in members],type=pa.int64())]
            names = ["sample_id"]
            for f in features+([label] if label else []):
                col = table.column(allowed[f]["ordinal"]).take(indices)
                mask = [present(v) for v in col.to_pylist()]
                arrays.append(pa.array([v if ok else None for v,ok in zip(col.to_pylist(),mask)],type=col.type))
                names.append(f)
                if f in features:
                    arrays.append(pa.array(mask,type=pa.bool_()))
                    names.append(f+"_observed")
            buf = io.BytesIO()
            pq.write_table(pa.Table.from_arrays(arrays,names=names),buf)
            z.writestr(name+".parquet",buf.getvalue())
        for name,value in {"manifest":manifest,"feature_dictionary":dictionary,"quality_report":report}.items():
            z.writestr(name+".json",json.dumps(value,ensure_ascii=False,indent=2))
    return output.getvalue()
