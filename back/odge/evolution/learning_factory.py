"""Metadata-only supervised examples. Unconfirmed candidates are not ground truth."""
import hashlib
from collections import defaultdict, Counter
from .reviewed_memory import latest_reviews, normalize, build_memory

def build_training(records, project_id, snapshot):
    records=[r for r in latest_reviews(records) if (r.project_id,r.ontology_id,r.ontology_version)==(project_id,snapshot.ontology_id,snapshot.version)]
    groups=defaultdict(list)
    for r in records:
        groups[(normalize(r.field_name),r.physical_type)].append(r)
    memory=build_memory(records,project_id,snapshot)
    concepts={c.concept_id:c for c in snapshot.concepts}
    rows=[]
    for key,hint in sorted(memory.items()):
        reviews=groups[key]
        positive=concepts[hint["concept_id"]]
        # 同一规范字段名始终落在同一分区，避免跨数据集同名泄漏。
        bucket=int(hashlib.sha256(key[0].encode()).hexdigest()[:8],16)%100
        split="train" if bucket<80 else "validation" if bucket<90 else "test"
        negatives=sorted((c for c in concepts.values() if c.concept_id!=positive.concept_id and
            (not c.physical_types or key[1] in c.physical_types)),
            key=lambda c:(c.semantic_type!=positive.semantic_type,c.concept_id))[:3]
        rows.append({"query":key[0],"physical_type":key[1],"positive_id":positive.concept_id,
            "positive":positive.label,"negative_candidates":[{"concept_id":c.concept_id,"text":c.label} for c in negatives],
            "negative_status":"unverified","split":split,"feedback_ids":hint["feedback_ids"]})
    return {"ontology_id":snapshot.ontology_id,"ontology_version":snapshot.version,
        "review_count":len(records),"rejected_count":sum(r.concept_id is None for r in records),
        "excluded_groups":len(groups)-len(memory),"sample_count":len(rows),
        "splits":dict(Counter(r["split"] for r in rows)),"samples":rows,
        "memory":[{"field":k[0],"physical_type":k[1],**v} for k,v in sorted(memory.items())]}
