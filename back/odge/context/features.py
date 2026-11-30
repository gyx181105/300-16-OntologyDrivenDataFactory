"""Extract bounded contextual evidence from a previous recognition pass."""
from collections import defaultdict
from collections.abc import Mapping
from odge.semantic.models import SemanticResult
from odge.semantic.type_system import SemanticType
from .graph import FieldContextGraph

def context_features(graph: FieldContextGraph, results: Mapping[int, SemanticResult]
                     ) -> dict[int, dict[SemanticType, float]]:
    output: dict[int, dict[SemanticType, float]] = defaultdict(dict)
    for edge in graph.edges:
        if edge.relation != "same_normalized_name":
            continue
        for target, neighbor in ((edge.source, edge.target), (edge.target, edge.source)):
            result = results.get(neighbor)
            if result is None or result.kind == SemanticType.UNKNOWN or not result.candidates:
                continue
            if result.uncertainty is not None and result.uncertainty.status != "resolved":
                continue
            candidate=next((c for c in result.candidates if c.kind==result.kind
                and not c.evidence.get("physical_conflict",0)
                and not c.evidence.get("temporal_conflict",0)),None)
            if candidate is None:
                continue
            score = edge.weight * candidate.score
            output[target][result.kind] = max(output[target].get(result.kind, 0.0), score)
    return dict(output)
