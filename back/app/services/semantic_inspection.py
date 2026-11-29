"""Read-only semantic proposals from the existing two-pass classifier."""
from app.services.inspection import inspect_snapshot
from odge.semantic.classifier import SemanticClassifier
from odge.context.builder import build_graph
from odge.context.features import context_features

def semantic_inspection(root, dataset):
    profile = inspect_snapshot(root, dataset)
    classifier = SemanticClassifier()
    first = {f.ordinal: classifier.recognize(f) for f in profile.fields}
    context = context_features(build_graph(profile), first)
    return {"sampled_rows": profile.sampled_rows, "truncated": profile.truncated,
            "fields": [classifier.recognize(f, context=context.get(f.ordinal)) for f in profile.fields]}

def graph_inspection(root, dataset):
    return build_graph(inspect_snapshot(root, dataset))
