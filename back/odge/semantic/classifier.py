"""Lexical, pattern, physical and optional contextual evidence fusion."""
from collections.abc import Mapping
from odge.profiling.models import FieldProfile
from .encoder import normalize
from .dimensions import describe
from .evidence_fusion import fuse
from .name_parser import composed_type
from .models import SemanticCandidate, SemanticResult
from .type_system import DEFAULT_TYPES, SemanticType, TypeDefinition
from .unknown_detection import assess

class SemanticClassifier:
    def __init__(self, definitions: tuple[TypeDefinition, ...] = DEFAULT_TYPES,
                 *, top_k: int = 5, threshold: float = .60, margin: float = .08):
        if top_k < 1 or not 0 <= threshold <= 1 or not 0 <= margin <= 1:
            raise ValueError("Invalid classifier configuration")
        self.definitions = definitions
        self.top_k, self.threshold, self.margin = top_k, threshold, margin

    def recognize(self, field: FieldProfile, *,
                  context: Mapping[SemanticType, float] | None = None) -> SemanticResult:
        name = normalize(field.name)
        candidates = []
        composed = composed_type(field.name)
        exact = any(name and name in {normalize(a) for a in d.aliases} for d in self.definitions)
        for d in self.definitions:
            aliases = [normalize(a) for a in d.aliases]
            lexical = 1.0 if name and name in aliases else 0.0
            composition = .8 if not exact and composed == d.kind and field.inferred_type in d.physical_types else 0.0
            lexical = max(lexical, composition)
            pattern = max((field.patterns.get(p, 0.0) for p in d.patterns), default=0.0)
            pattern = max(0.0, min(1.0, pattern))
            physical = float(field.inferred_type in d.physical_types)
            contextual = max(0.0, min(1.0, (context or {}).get(d.kind, 0.0)))
            # 日期形状只能证明通用日期，不能证明入院/出生等业务角色。
            if not lexical and d.kind in {SemanticType.BIRTH_DATE, SemanticType.ADMISSION_TIME}:
                continue
            if not lexical and not pattern:
                continue
            score, fusion = fuse(field, d.kind, lexical=lexical, pattern=pattern,
                                 physical=physical, contextual=contextual)
            candidates.append(SemanticCandidate(kind=d.kind, score=score,
                evidence={"lexical": lexical, "pattern": pattern, "physical": physical,
                          "context": contextual, "composition": composition, **fusion}))
        candidates.sort(key=lambda c: (-c.score, c.kind.value))
        kind, uncertainty = assess(candidates, threshold=self.threshold, margin=self.margin)
        return SemanticResult(ordinal=field.ordinal, name=field.name, kind=kind,
                              candidates=candidates[:self.top_k], review_required=True, reason=uncertainty.reason, uncertainty=uncertainty,
                              descriptor=describe(field, kind))
