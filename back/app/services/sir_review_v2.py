"""将可信服务端 SIR 快照转换为统一人工审核记录。"""
import hashlib
import json
from datetime import datetime, timezone
from odge.evolution.models import Feedback
from odge.sir.models_v2 import SemanticFieldV2

def ontology_digest(snapshot):
    payload=snapshot.model_dump(mode="json")
    for concept in payload["concepts"]:
        concept["physical_types"]=sorted(concept["physical_types"])
    return hashlib.sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def review_sir(*, sir, name, snapshot, dataset, project_id, reviewer_id, feedback_id, decision, concept_id):
    sir=SemanticFieldV2.model_validate(sir)
    if (sir.project_id,sir.snapshot_id,sir.ontology_id,sir.ontology_version)!=(project_id,dataset.id,snapshot.ontology_id,snapshot.version):
        raise ValueError("SIR scope mismatch")
    if decision=="accept":
        if sir.decision.status!="proposed" or not concept_id or concept_id!=sir.decision.concept_id:
            raise ValueError("Acceptance must match proposal")
        candidate=next((c for c in sir.candidates if c.concept_id==concept_id),None)
        if candidate is None or candidate.violations:
            raise ValueError("Invalid proposal")
    if concept_id is not None:
        concept=next((c for c in snapshot.concepts if c.concept_id==concept_id),None)
        if concept is None or (concept.physical_types and sir.physical_type not in concept.physical_types):
            raise ValueError("Incompatible concept")
    return Feedback(feedback_id=feedback_id,project_id=project_id,source_id=dataset.source_id,
        table_id=dataset.id,snapshot_id=dataset.id,field_id=sir.field_id,field_name=name,
        physical_type=sir.physical_type,ontology_id=snapshot.ontology_id,ontology_version=snapshot.version,
        reviewer_id=reviewer_id,reviewed_at=datetime.now(timezone.utc),decision=decision,concept_id=concept_id)
