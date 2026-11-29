"""Conservative abstention policy."""
from .models import SemanticCandidate
from .type_system import SemanticType

def decide(candidates: list[SemanticCandidate], *, threshold: float = .60,
           margin: float = .08) -> tuple[SemanticType, str]:
    if not 0 <= threshold <= 1 or not 0 <= margin <= 1:
        raise ValueError("Invalid decision threshold")
    if not candidates or candidates[0].score < threshold:
        return SemanticType.UNKNOWN, "insufficient_evidence"
    if len(candidates) > 1 and candidates[0].score-candidates[1].score < margin:
        return SemanticType.UNKNOWN, "ambiguous_candidates"
    return candidates[0].kind, "candidate_selected"
