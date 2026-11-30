"""独立评估指标：标准答案与预测严格分离，不依赖模型置信度。"""
from dataclasses import dataclass
from collections import Counter

@dataclass(frozen=True)
class EvaluationRow:
    field_id: str
    expected_semantic: str
    expected_concept: str | None
    semantic: str
    concept: str | None
    ranked_candidates: tuple[str, ...] | None = None
    constraint_violations: int = 0

def ratio(n: int, d: int) -> float | None:
    return n / d if d else None

def evaluate(rows: list[EvaluationRow]) -> dict:
    """空分母返回 None；错误正样本同时计入 FP 与 FN。"""
    if not rows or len({r.field_id for r in rows}) != len(rows):
        raise ValueError("Expected nonempty unique field IDs")
    positive = [r for r in rows if r.expected_concept is not None]
    negative = [r for r in rows if r.expected_concept is None]
    tp = sum(r.concept == r.expected_concept for r in positive)
    wrong = sum(r.concept is not None and r.concept != r.expected_concept for r in positive)
    false_map = sum(r.concept is not None for r in negative)
    missed = len(positive) - tp - wrong
    fp = wrong + false_map
    fn = len(positive) - tp
    labels = sorted({r.expected_semantic for r in rows} | {r.semantic for r in rows})
    per_class = {}
    for label in labels:
        a = sum(r.expected_semantic == label and r.semantic == label for r in rows)
        b = sum(r.semantic == label for r in rows) - a
        c = sum(r.expected_semantic == label for r in rows) - a
        per_class[label] = {"precision": ratio(a,a+b), "recall": ratio(a,a+c),
                            "f1": ratio(2*a,2*a+b+c), "support": a+c}
    # 只有完整、有序的检索阶段记录才计算 Recall@K 和 MRR。
    ranks = None
    if positive and all(r.ranked_candidates is not None for r in positive):
        ranks = []
        for r in positive:
            candidates = r.ranked_candidates or ()
            if len(set(candidates)) != len(candidates):
                raise ValueError("Duplicate ranked candidates")
            ranks.append(candidates.index(r.expected_concept)+1 if r.expected_concept in candidates else 0)
    errors = []
    for r in rows:
        reasons = []
        if r.semantic != r.expected_semantic:
            reasons.append("semantic_mismatch")
        if r.concept != r.expected_concept:
            reasons.append("false_mapping" if r.expected_concept is None else
                           "missed_mapping" if r.concept is None else "wrong_concept")
            if r.expected_concept is not None and r.ranked_candidates is not None and r.expected_concept not in r.ranked_candidates:
                reasons.append("retrieval_miss")
        if r.constraint_violations:
            reasons.append("constraint_violation")
        if reasons:
            errors.append({"field_id": r.field_id, "reasons": reasons})
    return {
        "total": len(rows), "positive": len(positive), "negative": len(negative),
        "semantic_accuracy": ratio(sum(r.semantic == r.expected_semantic for r in rows),len(rows)),
        "semantic_macro_f1": sum(v["f1"] or 0 for v in per_class.values())/len(labels),
        "semantic_per_class": per_class,
        "mapping_precision": ratio(tp,tp+fp), "mapping_recall": ratio(tp,tp+fn),
        "mapping_f1": ratio(2*tp,2*tp+fp+fn),
        "false_mapping_rate": ratio(false_map,len(negative)),
        "abstention_rate": ratio(sum(r.concept is None for r in rows),len(rows)),
        "correct_mapping": tp, "wrong_concept": wrong, "missed_mapping": missed,
        "false_mapping": false_map, "correct_rejection": len(negative)-false_map,
        "constraint_violations": sum(r.constraint_violations for r in rows),
        "recall_at_k": {str(k): ratio(sum(0 < rank <= k for rank in ranks),len(ranks)) if ranks is not None else None for k in (1,3,5,10,20)},
        "mrr": sum(1/rank if rank else 0 for rank in ranks)/len(ranks) if ranks else None,
        "errors": errors, "error_counts": dict(Counter(reason for e in errors for reason in e["reasons"])),
    }
