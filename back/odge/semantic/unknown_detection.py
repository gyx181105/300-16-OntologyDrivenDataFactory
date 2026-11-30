"""保守拒识：冲突候选不参与最终决策，保留诊断信息。"""
from .models import SemanticCandidate, SemanticUncertainty
from .type_system import SemanticType

def assess(candidates: list[SemanticCandidate], *, threshold: float=.60,
           margin: float=.08) -> tuple[SemanticType, SemanticUncertainty]:
    if not 0<=threshold<=1 or not 0<=margin<=1:
        raise ValueError("Invalid decision threshold")
    ranked=sorted(candidates,key=lambda c:(-c.score,c.kind.value))
    conflicts=[]
    for c in ranked:
        for key in ("temporal_conflict","physical_conflict"):
            if c.evidence.get(key,0)>0:
                conflicts.append(f"{c.kind.value}:{key}")
    # 明确名称与数据冲突时，不静默降级为其他语义。
    named_conflict=any(c.evidence.get("lexical",0)>0 and
        any(c.evidence.get(k,0)>0 for k in ("temporal_conflict","physical_conflict"))
        for c in ranked)
    eligible=[c for c in ranked if not any(c.evidence.get(k,0)>0
        for k in ("temporal_conflict","physical_conflict"))]
    top=eligible[0] if eligible else None
    gap=top.score-eligible[1].score if top and len(eligible)>1 else None
    kind=SemanticType.UNKNOWN
    if named_conflict or (not eligible and conflicts):
        status,reason="conflicted","conflicting_evidence"
    elif top is None or top.score<threshold or top.kind==SemanticType.UNKNOWN:
        status,reason="unknown","insufficient_evidence"
    elif gap is not None and (gap==0 or gap<margin):
        status,reason="ambiguous","ambiguous_candidates"
    else:
        kind=top.kind
        status,reason="resolved","candidate_selected"
    return kind,SemanticUncertainty(status=status,reason=reason,
        candidate_count=len(ranked),top_score=top.score if top else None,
        score_gap=gap,conflicts=conflicts)

def decide(candidates: list[SemanticCandidate], *, threshold: float=.60,
           margin: float=.08) -> tuple[SemanticType,str]:
    kind,report=assess(candidates,threshold=threshold,margin=margin)
    return kind,report.reason
