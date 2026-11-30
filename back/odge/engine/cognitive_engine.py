"""HEAE 统一入口。仅处理已采集证据，输出待审核 SIR。"""
from odge.evidence.contracts import Candidate, Evidence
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
