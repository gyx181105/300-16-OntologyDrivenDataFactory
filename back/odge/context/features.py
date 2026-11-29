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
            score = edge.weight * result.candidates[0].score
            output[target][result.kind] = max(output[target].get(result.kind, 0.0), score)
    return dict(output)
