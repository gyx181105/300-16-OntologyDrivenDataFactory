"""HEAE 保守仲裁：硬约束优先，相关通道不重复累计。"""
from .contracts import Candidate, Decision

GROUPS = {
    "lexical": "retrieval", "dense": "retrieval", "reranker": "retrieval",
    "profile": "context", "context": "context", "memory": "memory",
    "semantic_llm": "reasoning", "expert_llm": "reasoning",
}
WEIGHTS = {"retrieval": .35, "context": .25, "memory": .25, "reasoning": .30}

def arbitrate(candidates: list[Candidate], *, threshold: float = .55, margin: float = .10) -> Decision:
    if not 0 < threshold <= 1 or not 0 < margin <= 1:
        raise ValueError("Invalid thresholds")
    if len({c.concept_id for c in candidates}) != len(candidates):
        raise ValueError("Duplicate candidates")
    scores = {}
    for candidate in candidates:
        if candidate.violations:
            continue
        positive, negative = {}, {}
        for item in candidate.evidence:
            if item.concept_id != candidate.concept_id:
                raise ValueError("Evidence scope mismatch")
            group = GROUPS[item.channel]
            target = positive if item.polarity == "support" else negative
            target[group] = max(target.get(group, 0), item.support)
        # 至少两个证据组支持，且存在非模型推理证据。
        if sum(v >= .5 for v in positive.values()) < 2:
            continue
        if any(v >= .8 for v in negative.values()):
            continue
        scores[candidate.concept_id] = max(0., min(1., sum(
            weight * (positive.get(group, 0) - negative.get(group, 0))
            for group, weight in WEIGHTS.items()
        )))
    ranked = sorted(scores, key=lambda key: (-scores[key], key))
    if not ranked or scores[ranked[0]] < threshold:
        return Decision(status="unmapped", scores=scores, reason="insufficient_evidence")
    if len(ranked) > 1 and scores[ranked[0]] - scores[ranked[1]] < margin:
        return Decision(status="ambiguous", scores=scores, reason="small_margin")
    return Decision(status="proposed", concept_id=ranked[0], scores=scores, reason="supported")
