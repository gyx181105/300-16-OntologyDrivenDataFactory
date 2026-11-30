import pytest
from odge.evaluation.metrics import EvaluationRow, evaluate

def test_mapping_metrics():
    rows = [
        EvaluationRow("1","a","A","a","A",("B","A")),
        EvaluationRow("2","a","A","b","B",("B",)),
        EvaluationRow("3","a","A","a",None,()),
        EvaluationRow("4","b",None,"b","B",("B",)),
        EvaluationRow("5","b",None,"b",None,()),
    ]
    r = evaluate(rows)
    assert r["semantic_accuracy"] == .8
    assert r["mapping_precision"] == pytest.approx(1/3)
    assert r["mapping_recall"] == pytest.approx(1/3)
    assert r["mapping_f1"] == pytest.approx(1/3)
    assert r["false_mapping_rate"] == .5
    assert r["recall_at_k"]["1"] == 0
    assert r["recall_at_k"]["3"] == pytest.approx(1/3)
    assert r["mrr"] == pytest.approx(1/6)
    assert r["error_counts"]["retrieval_miss"] == 2

def test_missing_telemetry():
    r = evaluate([EvaluationRow("1","a","A","a",None)])
    assert r["mapping_precision"] is None
    assert r["false_mapping_rate"] is None
    assert r["recall_at_k"]["20"] is None

def test_duplicate_ids():
    row = EvaluationRow("1","a",None,"a",None)
    with pytest.raises(ValueError):
        evaluate([row,row])
