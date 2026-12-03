import pyarrow as pa
import pytest
from odge.training.metrics import compute_metrics

def fixture():
    table = pa.table({
        "id": ["a", "b", "c", "d", "e"],
        "x": [1.0, 2.0, None, 4.0, 5.0],
        "y": ["m", "f", "m", "f", "m"],
        "label": [1, 0, 1, 0, 1],
    })
    fields = [
        dict(field_id=f"f{i}", ordinal=i, name=n, label=n, role="none", review="confirmed")
        for i, n in enumerate(table.column_names)
    ]
    config = dict(
        mode="supervised",
        entity_field="f0",
        features=["f1", "f2"],
        label="f3",
        train_percent=60,
        focus_feature="f1",
    )
    return table, fields, config

def test_metrics_snapshot_core():
    t, f, c = fixture()
    snap = compute_metrics(t, f, c)
    assert snap["overview"]["source_records"] == 5
    assert snap["overview"]["valid_samples"] == 5
    assert snap["overview"]["feature_count"] == 2
    assert snap["feature_distribution"]["kind"] == "numeric"
    assert snap["missing_matrix"]["sampled_cols"] == 2
    assert snap["label"]["available"] is True
    assert snap["clinical_text"]["available"] is False
    assert snap["temporal"]["available"] is False
    assert snap["multimodal"]["available"] is False
    assert snap["quality"]["checks"][-1]["status"] == "unconfigured"

def test_metrics_rejects_unconfirmed():
    t, f, c = fixture()
    f[1]["review"] = "pending"
    with pytest.raises(ValueError):
        compute_metrics(t, f, c)
