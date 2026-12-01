from types import SimpleNamespace
from odge.ontology.concepts import OntologySnapshot
from app.services.table_ontology_promote import (
    collect_confirmed,
    default_policies,
    merge_draft_concepts,
    build_feedback_rows,
)


def sample_result():
    return {
        "fields": [
            {"field_id": "f0", "name": "pat_id", "physical_type": "string"},
            {"field_id": "f1", "name": "group_name", "physical_type": "string"},
        ],
        "draft": {
            "concepts": [
                {"concept_id": "c_patient", "label": "患者编号", "description": "患者"},
                {"concept_id": "c_group", "label": "研究分组", "description": "分组"},
            ],
            "mappings": [
                {"field_id": "f0", "concept_id": "c_patient", "description": "患者标识", "business_name": "患者标识"},
                {"field_id": "f1", "concept_id": "c_group", "description": "分组名", "business_name": "研究分组"},
            ],
            "relations": [],
            "rules": [],
        },
        "reviews": {"f0": "confirmed", "f1": "confirmed"},
        "business_names": {"f0": "患者标识", "f1": "研究分组"},
    }


def test_collect_and_merge_reuses_existing_label():
    result = sample_result()
    confirmed = collect_confirmed(result)
    assert len(confirmed) == 2
    snapshot = OntologySnapshot.model_validate({
        "ontology_id": "medical",
        "version": "0.1.0",
        "concepts": [{
            "concept_id": "medical.patient_id",
            "label": "患者编号",
            "aliases": ["pat_id"],
            "semantic_type": "person_identifier",
            "physical_types": ["string", "integer"],
        }],
    })
    next_snap, id_map, changed = merge_draft_concepts(
        snapshot,
        draft_concepts=result["draft"]["concepts"],
        confirmed_fields=confirmed,
    )
    assert id_map["c_patient"] == "medical.patient_id"
    assert id_map["c_group"] not in {"medical.patient_id"}
    assert changed
    assert any(c.concept_id == id_map["c_group"] for c in next_snap.concepts)
    policies = default_policies([id_map["c_patient"], id_map["c_group"]])
    assert len(policies) == 2
    assert all(p.normalize == "trim" and not p.required for p in policies)


def test_build_feedback_rows():
    result = sample_result()
    confirmed = collect_confirmed(result)
    snapshot = OntologySnapshot.model_validate({
        "ontology_id": "medical",
        "version": "0.1.0",
        "concepts": [
            {"concept_id": "c_patient", "label": "患者编号", "semantic_type": "person_identifier", "physical_types": ["string"]},
            {"concept_id": "c_group", "label": "研究分组", "semantic_type": "category", "physical_types": ["string"]},
        ],
    })
    dataset = SimpleNamespace(id="ds1", source_id="src1")
    rows = build_feedback_rows(
        project_id="p1",
        dataset=dataset,
        reviewer_id="u1",
        snapshot=snapshot,
        confirmed_fields=confirmed,
        concept_id_map={"c_patient": "c_patient", "c_group": "c_group"},
    )
    assert len(rows) == 2
    assert {r.decision for r in rows} == {"correct"}
    assert all(r.ontology_version == "0.1.0" for r in rows)
