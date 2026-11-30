"""生产观测指标；未审核和缺失遥测不作为正确或零成本。"""
from math import ceil
from collections import Counter
from .metrics import ratio
from .telemetry import aggregate

def summarize(total_fields, batches):
    telemetry=[]
    for _,items in batches:
        if items and items[0].get('batch_telemetry') is not None:
            telemetry.append(items[0]['batch_telemetry'])
    latest={}
    for batch_id, items in batches:
        for item in items:
            sir=item["sir"]
            latest.setdefault(sir["field_id"],(batch_id,item))
    rows=[]
    for field_id,(batch_id,item) in latest.items():
        sir=item["sir"]
        decision=sir["decision"]
        review=item.get("evaluation_review")
        predicted=decision["concept_id"] if decision["status"]=="proposed" else None
        candidates=sir["candidates"]
        expected=review["concept_id"] if review is not None else None
        reasons=[]
        # 拒绝建议不等于确认不存在正确本体概念。
        if review is not None and expected is not None and predicted!=expected:
            reasons.append("false_mapping" if expected is None else "missed_mapping" if predicted is None else "wrong_concept")
            if expected is not None:
                candidate=next((c for c in candidates if c["concept_id"]==expected),None)
                if candidate is None:
                    reasons.append("expected_candidate_absent")
                elif candidate["violations"]:
                    reasons.append("expected_candidate_constraint")
                else:
                    reasons.append("expected_candidate_not_selected")
        if review is not None and expected is None and predicted is not None:
            reasons.append("proposal_rejected")
        recognition=sir.get("semantic_recognition") or {}
        uncertainty=recognition.get("uncertainty")
        rows.append({"semantic_uncertainty":uncertainty,"diagnostics":reasons,"decision_reason":decision["reason"],
            "candidate_ids":[c["concept_id"] for c in candidates],
            "algorithm_version":sir.get("algorithm_version"),
            "field_id":field_id,"batch_id":batch_id,"name":item["name"],
            "semantic":sir["semantic_type"],"status":decision["status"],
            "concept_id":predicted,"review":review,
            "elapsed_seconds":item.get("elapsed_seconds"),
            "constraint_violations":sum(len(c["violations"]) for c in sir["candidates"]
                if c["concept_id"]==decision["concept_id"])})
    mapped=[r for r in rows if r["status"]=="proposed" and r["concept_id"] is not None]
    reviewed=[r for r in rows if r["review"] is not None]
    reviewed_mapped=[r for r in mapped if r["review"] is not None]
    correct=sum(r["concept_id"]==r["review"]["concept_id"] for r in reviewed_mapped)
    positive=[r for r in reviewed if r["review"]["concept_id"] is not None]
    negative=[]  # 当前审核协议没有独立的已确认不可映射标签。
    times=sorted(r["elapsed_seconds"] for r in rows if r["elapsed_seconds"] is not None)
    return {"total_fields":total_fields,"observed_fields":len(rows),"batch_count":len(batches),
        "batch_window_limit":200,"mapped_fields":len(mapped),"reviewed_fields":len(reviewed),
        "reviewed_mapped_fields":len(reviewed_mapped),"correct_mapped_fields":correct,
        "mapping_coverage":ratio(len(mapped),len(rows)),
        "review_coverage":ratio(len(reviewed),len(rows)),
        "reviewed_precision":ratio(correct,len(reviewed_mapped)),
        "reviewed_recall":ratio(sum(r["concept_id"]==r["review"]["concept_id"] for r in positive),len(positive)),
        "reviewed_false_mapping_rate":ratio(sum(r["concept_id"] is not None for r in negative),len(negative)),
        "reviewed_positive_fields":len(positive),"reviewed_negative_fields":len(negative),
        "rejected_fields":sum(r["review"]["concept_id"] is None for r in reviewed),
        "semantic_accuracy":None,"api_cost":None,"model_telemetry":aggregate(telemetry),
        "batch_telemetry":[{"batch_id":bid,**items[0]["batch_telemetry"]} for bid,items in batches
            if items and items[0].get("batch_telemetry") is not None],
        "latency_samples":len(times),"mean_seconds":sum(times)/len(times) if times else None,
        "p95_seconds":times[ceil(.95*len(times))-1] if times else None,
        "diagnostic_counts":dict(Counter(reason for row in rows for reason in row["diagnostics"])),
        "semantic_status_counts":dict(Counter((r["semantic_uncertainty"] or {}).get("status","unrecorded") for r in rows)),
        "fields":rows}
