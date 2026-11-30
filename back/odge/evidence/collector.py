"""从真实检索结果采集证据；不伪造上下文或历史审核证据。"""
from odge.retrieval.hybrid_pipeline import RankedConcept
from .contracts import Evidence
from .normalizer import rank_support

def collect_retrieval(hits: list[RankedConcept]) -> list[Evidence]:
    result = []
    for hit in hits:
        for item in hit.evidence:
            if item["channel"] not in ("dense", "lexical"):
                raise ValueError("Unknown retrieval channel")
            result.append(Evidence(concept_id=hit.concept_id, channel=item["channel"],
                support=rank_support(item["rank"]), source="hybrid_retrieval"))
        result.append(Evidence(concept_id=hit.concept_id, channel="reranker",
            support=rank_support(hit.final_rank), source="reranker_rank"))
    return result
