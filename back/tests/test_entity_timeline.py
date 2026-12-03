import pyarrow as pa
from odge.timeline.engine import timeline, entities

def test_reference_is_not_observation_date():
    table=pa.table({"id":["p"],"surgery":["2026-01-01"],"afp":[12]})
    fields=[{"field_id":f"f{i}","ordinal":i,"label":n,"role":r,"phase":p,"time_ref":ref,"concept_id":None} for i,(n,r,p,ref) in enumerate([("id","none",None,None),("surgery","anchor",None,None),("afp","timed","postoperative","f1")])]
    assert entities(table,fields,"f0")["items"]==["p"]
    result=timeline(table,fields,"f0","p","f1")
    assert result["records"][0]["relative_day"]==0
    assert result["records"][1]["date"] is None
    assert result["records"][1]["anchor_date"]=="2026-01-01"
