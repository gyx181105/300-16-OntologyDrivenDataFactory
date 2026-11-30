"""HEAE 统一入口。仅处理已采集证据，输出待审核 SIR。"""
from odge.evidence.contracts import Candidate, Evidence, Decision
from odge.evidence.constraints import violations
from odge.evidence.arbitration import arbitrate
from odge.ontology.concepts import OntologySnapshot
from odge.sir.models_v2 import SemanticFieldV2

def resolve_field(*, snapshot: OntologySnapshot, project_id: str, snapshot_id: str,
                  field_id: str, physical_type: str, semantic_type: str,
                  evidence: list[Evidence]) -> SemanticFieldV2:
    grouped = {}
    for item in evidence:
        grouped.setdefault(item.concept_id, []).append(item)
    candidates = tuple(Candidate(
        concept_id=key, evidence=tuple(items),
        violations=violations(snapshot, key, physical_type, semantic_type)
    ) for key, items in sorted(grouped.items()))
    return SemanticFieldV2(
        field_id=field_id, project_id=project_id, snapshot_id=snapshot_id,
        ontology_id=snapshot.ontology_id, ontology_version=snapshot.version,
        physical_type=physical_type, semantic_type=semantic_type,
        candidates=candidates, decision=arbitrate(list(candidates)),
    )


class CognitiveEngine:
    """统一认知入口；所有输出仍需人工审核。"""

    def __init__(self, pipeline):
        self.pipeline = pipeline

    def inspect(self, *, scope, snapshot, snapshot_id: str, field, reviewed_records=(), reasoning_enabled=True, profile_evidence=(), semantic_recognition=None):
        from odge.evidence.collector import collect_retrieval
        from infrastructure.model_gateway.router import route_reasoning
        if (scope.ontology_id, scope.ontology_version) != (snapshot.ontology_id, snapshot.version):
            raise ValueError("Ontology scope mismatch")
        if semantic_recognition is not None:
            if (semantic_recognition.name != field.name or
                    semantic_recognition.kind != field.initial_semantic):
                raise ValueError("Semantic recognition scope mismatch")
            report=semantic_recognition.uncertainty
            if report is not None and report.status=="conflicted":
                # 不允许检索或推理覆盖 USTS 阻断冲突；人工仍可纠正。
                return SemanticFieldV2(field_id=field.field_id,project_id=scope.project_id,
                    snapshot_id=snapshot_id,ontology_id=snapshot.ontology_id,
                    ontology_version=snapshot.version,physical_type=field.physical_type,
                    semantic_type="unknown",candidates=(),
                    decision=Decision(status="unmapped",reason="usts_conflicting_evidence"),
                    semantic_recognition=semantic_recognition,algorithm_version="heae-2.0.1")
        hits = self.pipeline.retrieve(scope, field.render())
        from odge.evidence.memory import collect_memory
        memory = collect_memory(reviewed_records, scope.project_id, snapshot, field)
        ids = {hit.concept_id for hit in hits} | {item.concept_id for item in memory}
        concepts = [c for c in snapshot.concepts if c.concept_id in ids]
        if ids != {c.concept_id for c in concepts}:
            raise ValueError("Unknown retrieved concept")
        evidence = collect_retrieval(hits) + memory + [e for e in profile_evidence if e.concept_id in ids]
        semantic = field.initial_semantic
        if concepts and reasoning_enabled:
            prediction, channel = route_reasoning(self.pipeline.gateway, field, concepts)
            if prediction.uncertainty == "low":
                semantic = prediction.semantic_type
                if prediction.concept_id is not None:
                    evidence.append(Evidence(concept_id=prediction.concept_id,
                        channel=channel, support=1.0, source="structured_reasoning"))
        result = resolve_field(snapshot=snapshot, project_id=scope.project_id,
            snapshot_id=snapshot_id, field_id=field.field_id,
            physical_type=str(field.physical_type), semantic_type=str(semantic),
            evidence=evidence)
        if semantic_recognition is not None:
            return result.model_copy(update={"semantic_recognition":semantic_recognition,"algorithm_version":"heae-2.0.1"})
        return result
