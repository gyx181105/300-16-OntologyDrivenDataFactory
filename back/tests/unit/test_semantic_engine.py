"""Synthetic semantic engine regression tests."""
from odge.profiling.profiler import profile_fields
from odge.semantic.classifier import SemanticClassifier
from odge.semantic.type_system import SemanticType as T
from odge.semantic.encoder import HashEncoder, cosine
from odge.semantic.clustering import cluster_fields
from odge.context.builder import build_graph
from odge.context.features import context_features

def test_recognition():
    profile = profile_fields(["PAT_ID", "XM", "CSRQ", "AFP", "Z003"],
                             [("001", "Synthetic", "2000-01-01", 12.5, "abc")])
    results = [SemanticClassifier().recognize(f) for f in profile.fields]
    assert [r.kind for r in results] == [T.PERSON_IDENTIFIER, T.PERSON_NAME,
                                        T.BIRTH_DATE, T.LAB_MEASUREMENT, T.UNKNOWN]
    assert all(r.review_required for r in results)

def test_pattern_phone():
    # 无名称支持时需至少 3 个非空样本，强模式才可独立触发。
    field = profile_fields(["x"], [("13831600000",)] * 3).fields[0]
    assert SemanticClassifier().recognize(field).kind == T.PHONE

def test_incompatible_type():
    field = profile_fields(["AFP"], [("not numeric",)]).fields[0]
    assert SemanticClassifier().recognize(field).kind == T.UNKNOWN

def test_encoder():
    encoder = HashEncoder()
    assert cosine(encoder.encode("PAT_ID"), encoder.encode("pat id")) > .999
    assert cosine(encoder.encode(""), encoder.encode("id")) == 0

def test_graph_context():
    profile = profile_fields(["PAT_ID", "pat id"], [("001", "002")])
    graph = build_graph(profile)
    results = {f.ordinal: SemanticClassifier().recognize(f) for f in profile.fields}
    context = context_features(graph, results)
    assert context[0][T.PERSON_IDENTIFIER] > 0
    assert len(graph.edges) == 2

def test_sparse_wide_graph():
    profile = profile_fields([f"f{i}" for i in range(15400)], [list(range(15400))])
    graph = build_graph(profile)
    assert len(graph.nodes) == 15400
    assert len(graph.edges) == 15399

def test_clustering():
    assert cluster_fields([(0, "PAT_ID"), (1, "pat id"), (2, "other")]) == [(0, 1)]
