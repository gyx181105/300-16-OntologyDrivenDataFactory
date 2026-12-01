from pathlib import Path

from app.services.table_ontology_drafts import (
    load_table_ontology_draft,
    save_table_ontology_draft,
)


def test_save_and_load_draft_with_stale_flag(tmp_path: Path) -> None:
    result = {
        "dataset_id": "ds-1",
        "sampled_rows": 3,
        "total_rows": 10,
        "fields": [],
        "draft": {"concepts": [], "mappings": [], "relations": [], "rules": []},
        "status": "draft",
    }
    saved = save_table_ontology_draft(
        tmp_path,
        project_id="proj-1",
        dataset_id="ds-1",
        content_hash="hash-a",
        sample_limit=3,
        result=result,
    )
    assert saved["stale"] is False
    assert saved["result"]["dataset_id"] == "ds-1"

    fresh = load_table_ontology_draft(
        tmp_path,
        project_id="proj-1",
        dataset_id="ds-1",
        content_hash="hash-a",
    )
    assert fresh is not None
    assert fresh["stale"] is False
    assert fresh["sample_limit"] == 3

    stale = load_table_ontology_draft(
        tmp_path,
        project_id="proj-1",
        dataset_id="ds-1",
        content_hash="hash-b",
    )
    assert stale is not None
    assert stale["stale"] is True

    missing = load_table_ontology_draft(
        tmp_path,
        project_id="proj-1",
        dataset_id="missing",
        content_hash="hash-a",
    )
    assert missing is None


def test_regenerate_overwrites_same_file(tmp_path: Path) -> None:
    first = {
        "dataset_id": "ds-1",
        "sampled_rows": 1,
        "total_rows": 1,
        "fields": [],
        "draft": {"concepts": [{"concept_id": "c1"}], "mappings": [], "relations": [], "rules": []},
        "status": "draft",
    }
    second = {
        **first,
        "draft": {"concepts": [{"concept_id": "c2"}], "mappings": [], "relations": [], "rules": []},
    }
    save_table_ontology_draft(
        tmp_path,
        project_id="proj-1",
        dataset_id="ds-1",
        content_hash="h1",
        sample_limit=2,
        result=first,
    )
    save_table_ontology_draft(
        tmp_path,
        project_id="proj-1",
        dataset_id="ds-1",
        content_hash="h2",
        sample_limit=5,
        result=second,
    )
    loaded = load_table_ontology_draft(
        tmp_path,
        project_id="proj-1",
        dataset_id="ds-1",
        content_hash="h2",
    )
    assert loaded is not None
    assert loaded["sample_limit"] == 5
    assert loaded["result"]["draft"]["concepts"][0]["concept_id"] == "c2"
    assert loaded["stale"] is False
