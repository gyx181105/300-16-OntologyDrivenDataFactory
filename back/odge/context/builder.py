"""Build sparse structural context, not inferred foreign keys."""
from odge.profiling.models import DatasetProfile
from odge.semantic.clustering import cluster_fields
from .graph import FieldContextGraph, FieldNode, FieldEdge

def build_graph(profile: DatasetProfile) -> FieldContextGraph:
    fields = sorted(profile.fields, key=lambda f: f.ordinal)
    if len({f.ordinal for f in fields}) != len(fields):
        raise ValueError("Duplicate field ordinal")
    nodes = [FieldNode(ordinal=f.ordinal, name=f.name, physical_type=f.inferred_type) for f in fields]
    edges = [FieldEdge(source=a.ordinal, target=b.ordinal, relation="adjacent", weight=.25)
             for a,b in zip(fields, fields[1:])]
    for group in cluster_fields((f.ordinal, f.name) for f in fields):
        edges.extend(FieldEdge(source=group[0], target=i, relation="same_normalized_name", weight=1)
                     for i in group[1:])
    return FieldContextGraph(nodes=nodes, edges=edges)
