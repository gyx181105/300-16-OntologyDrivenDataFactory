from pathlib import Path
from app.services.training_builds import package_path, summarize_from_metrics, write_package

def test_write_package_and_summary(tmp_path: Path):
    path = write_package(tmp_path, "p1", "d1", "b1", b"PK\x03\x04fake")
    assert path.is_file()
    assert path == package_path(tmp_path, "p1", "d1", "b1")
    summary = summarize_from_metrics(
        {"overview": {"source_records": 10, "valid_samples": 8, "feature_count": 3, "split_counts": {"train": 5}}},
        {"mode": "static", "entity_field": "f0", "features": ["f1"]},
    )
    assert summary["valid_samples"] == 8
    assert summary["mode"] == "static"
