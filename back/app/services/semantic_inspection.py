"""Read-only field context graph from snapshot profiles."""
from app.services.inspection import inspect_snapshot
from odge.context.builder import build_graph


def graph_inspection(root, dataset):
    return build_graph(inspect_snapshot(root, dataset))
