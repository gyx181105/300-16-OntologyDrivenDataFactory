"""累计计数器差分；仅保存数值和模型标识。"""

def delta(before, after):
    result={}
    for slot,stats in after["slots"].items():
        old=before["slots"].get(slot,{})
        result[slot]={k:max(0,v-old.get(k,0)) for k,v in stats.items()}
    previous={(r["slot"],r["provider"]):r for r in before["http"]}
    http=[]
    for row in after["http"]:
        old=previous.get((row["slot"],row["provider"]),{})
        http.append({"slot":row["slot"],"provider":row["provider"],
            **{k:max(0,v-old.get(k,0)) for k,v in row.items()
               if type(v) in (int,float)}})
    return {"slots":result,"http":http}

def aggregate(records):
    slots={}
    http={}
    for record in records:
        for slot,stats in record["slots"].items():
            target=slots.setdefault(slot,{})
            for key,value in stats.items():
                target[key]=target.get(key,0)+value
        for row in record["http"]:
            target=http.setdefault((row["slot"],row["provider"]),
                {"slot":row["slot"],"provider":row["provider"]})
            for key,value in row.items():
                if type(value) in (int,float):
                    target[key]=target.get(key,0)+value
    return {"observed_batches":len(records),"slots":slots,"http":list(http.values()),
        "api_cost":None,"cost_status":"unpriced","token_scope":"reported_http_usage_only"}
