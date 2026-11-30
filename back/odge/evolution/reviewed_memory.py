"""Conservative metadata-only reuse. Conflicting reviews abstain."""
from collections import defaultdict
import unicodedata
from .models import Feedback

def normalize(name):
    return unicodedata.normalize("NFKC", name).strip().casefold()

def latest_reviews(records):
    latest = {}
    for record in records:
        key = (record.project_id, record.snapshot_id, record.field_id,
               record.ontology_id, record.ontology_version)
        previous = latest.get(key)
        if previous is None or (record.reviewed_at, record.feedback_id) > (previous.reviewed_at, previous.feedback_id):
            latest[key] = record
    return list(latest.values())

def build_memory(records, project_id, snapshot):
    groups = defaultdict(list)
    concepts = {c.concept_id: c for c in snapshot.concepts}
    for record in latest_reviews(records):
        if (record.project_id, record.ontology_id, record.ontology_version) != (project_id, snapshot.ontology_id, snapshot.version):
            continue
        groups[(normalize(record.field_name), record.physical_type)].append(record)
    memory = {}
    for key, reviews in groups.items():
        labels = {r.concept_id for r in reviews}
        if len(labels) != 1 or None in labels:
            continue
        concept_id = next(iter(labels))
        concept = concepts.get(concept_id)
        if concept is None or (concept.physical_types and key[1] not in concept.physical_types):
            continue
        memory[key] = {"concept_id": concept_id, "support": len(reviews),
                       "feedback_ids": sorted(r.feedback_id for r in reviews),
                       "review_required": True}
    return memory

def training_labels(records: list[Feedback]):
    return [{"field_name": r.field_name, "physical_type": r.physical_type,
             "ontology_id": r.ontology_id, "ontology_version": r.ontology_version,
             "concept_id": r.concept_id, "decision": r.decision,
             "feedback_id": r.feedback_id, "snapshot_id": r.snapshot_id,
             "field_id": r.field_id, "reviewed_at": r.reviewed_at.isoformat()}
            for r in sorted(latest_reviews(records), key=lambda r: r.feedback_id)]
