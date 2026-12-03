"""Read-only timeline projection. Never infer event dates or states."""
from datetime import date
import math
import pyarrow as pa
from app.services.temporal import normalize_date

def configuration(table, result):
    fields = result["fields"]
    mappings = {m["field_id"]: m for m in result["draft"]["mappings"]}
    reviews = result.get("reviews") or {}
    out = []
    for i, field in enumerate(fields):
        fid = field["field_id"]
        if fid != f"f{i}" or i >= table.num_columns or field["name"] != table.column_names[i]:
            raise ValueError("Source schema mismatch")
        m = mappings.get(fid, {})
        if reviews.get(fid) == "confirmed":
            out.append({"field_id": fid, "ordinal": i, "name": field["name"],
                        "label": m.get("business_name") or field["name"],
                        "role": m.get("temporal_role", "none"), "phase": m.get("phase"),
                        "time_ref": m.get("time_ref"), "concept_id": m.get("concept_id")})
    if len(fields) != table.num_columns:
        raise ValueError("Source schema mismatch")
    return out

def _field(fields, fid):
    for f in fields:
        if f["field_id"] == fid:
            return f
    raise ValueError("Select a confirmed field")

def _key(value):
    if value is None or not str(value).strip():
        return None
    return str(value)

def entities(table, fields, entity_field, search="", offset=0, limit=100):
    f = _field(fields, entity_field)
    keys = sorted({k for v in table.column(f["ordinal"]).to_pylist()
                   if (k := _key(v)) is not None and search.casefold() in k.casefold()})
    return {"items": keys[offset:offset+limit], "total": len(keys)}

def timeline(table, fields, entity_field, entity_id, anchor_field=None, state_fields=()):
    entity = _field(fields, entity_field)
    anchor = _field(fields, anchor_field) if anchor_field else None
    if anchor and anchor["role"] != "anchor":
        raise ValueError("Invalid anchor")
    states = set(state_fields)
    for fid in states:
        if _field(fields, fid)["role"] != "timed":
            raise ValueError("State field must be timed")
    indices = [i for i,v in enumerate(table.column(entity["ordinal"]).to_pylist()) if _key(v) == entity_id]
    if not indices:
        raise ValueError("Entity not found")
    if len(indices) * len(fields) > 100000:
        raise ValueError("Entity timeline exceeds record budget")
    by_id = {f["field_id"]: f for f in fields}
    # Ordinal access also supports duplicate physical names.
    cols = {f["field_id"]: table.column(f["ordinal"]).take(pa.array(indices, type=pa.int64())).to_pylist() for f in fields}
    anchors = {normalize_date(v) for v in cols[anchor_field]} - {None} if anchor else set()
    origin = next(iter(anchors)) if len(anchors) == 1 else None
    records = []
    for j, source_row in enumerate(indices):
        for f in fields:
            fid = f["field_id"]
            if fid == entity_field or f["role"] not in ("anchor", "timed"):
                continue
            v = cols[fid][j]
            if v is None or not str(v).strip():
                continue
            if isinstance(v, float) and not math.isfinite(v):
                continue
            ref = by_id.get(f["time_ref"])
            ref_date = normalize_date(cols[ref["field_id"]][j]) if ref and ref["role"] == "anchor" else None
            # A reference to surgery does not mean a pre/postoperative observation occurred on surgery day.
            actual = normalize_date(v) if f["role"] == "anchor" else None
            relative = (date.fromisoformat(actual)-date.fromisoformat(origin)).days if actual and origin else None
            records.append({"field_id": fid, "concept_id": f["concept_id"], "label": f["label"],
                            "kind": "event" if f["role"] == "anchor" else ("state" if fid in states else "observation"),
                            "value": v if isinstance(v,(str,int,float,bool)) else str(v),
                            "date": actual, "anchor_date": ref_date, "relative_day": relative,
                            "phase": f["phase"], "source_row": source_row,
                            "quality": "date" if actual else ("phase" if f["phase"] else "unknown")})
    records.sort(key=lambda r: (r["date"] is None, r["date"] or "", r["source_row"], r["field_id"]))
    return {"entity_id": entity_id, "origin": origin, "anchor_ambiguous": len(anchors)>1, "records": records}
