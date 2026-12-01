"""Version-pinned local ontology reads and read-only SIR proposals."""
import json
import re
import tempfile
from pathlib import Path
from odge.ontology.concepts import OntologySnapshot
from odge.ontology.alignment import OntologyAligner
from odge.matching.retriever import ConceptRetriever
from odge.semantic.classifier import SemanticClassifier
from odge.context.builder import build_graph
from odge.context.features import context_features
from app.services.inspection import inspect_snapshot

def _ontology_path(config, ontology_id: str, version: str) -> Path:
    if not all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", s) for s in (ontology_id, version)):
        raise ValueError("Invalid ontology identifier")
    root = config.local_path.resolve()
    path = (root / ontology_id / (version + ".json")).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Invalid ontology path")
    return path

def load_ontology(config, project):
    if config.provider != "local":
        raise NotImplementedError("KEE transport not configured")
    ontology_id = project.ontology_id or config.ontology_id
    version = project.ontology_version or config.ontology_version
    path = _ontology_path(config, ontology_id, version)
    with path.open("rb") as stream:
        payload = stream.read(8 * 1024**2 + 1)
    if len(payload) > 8 * 1024**2:
        raise ValueError("Ontology exceeds budget")
    snapshot = OntologySnapshot.model_validate_json(payload)
    if (snapshot.ontology_id, snapshot.version) != (ontology_id, version):
        raise ValueError("Ontology version mismatch")
    if len(snapshot.concepts) > 20000:
        raise ValueError("Ontology exceeds concept budget")
    return snapshot

def save_ontology(config, snapshot: OntologySnapshot) -> OntologySnapshot:
    """Atomic rewrite of the local ontology snapshot file (same id/version)."""
    if config.provider != "local":
        raise NotImplementedError("KEE transport not configured")
    if len(snapshot.concepts) > 20000:
        raise ValueError("Ontology exceeds concept budget")
    path = _ontology_path(config, snapshot.ontology_id, snapshot.version)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = snapshot.model_dump(mode="json")
    for concept in payload["concepts"]:
        concept["physical_types"] = sorted(concept.get("physical_types") or [])
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if len(text.encode("utf-8")) > 8 * 1024**2:
        raise ValueError("Ontology exceeds budget")
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False,
    ) as handle:
        handle.write(text)
        temp_name = handle.name
    Path(temp_name).replace(path)
    return snapshot

def align_snapshot(root, dataset, snapshot):
    profile = inspect_snapshot(root, dataset)
    classifier = SemanticClassifier()
    first = {f.ordinal: classifier.recognize(f) for f in profile.fields}
    context = context_features(build_graph(profile), first)
    aligner = OntologyAligner(ConceptRetriever(snapshot))
    return {"ontology_id": snapshot.ontology_id, "ontology_version": snapshot.version,
            "sampled_rows": profile.sampled_rows, "truncated": profile.truncated,
            "fields": [aligner.align(f, classifier.recognize(f, context=context.get(f.ordinal)),
                       field_id=f"f{f.ordinal}", source_id=dataset.source_id, table_id=dataset.id,
                       snapshot_id=dataset.id, profile_ref=f"{dataset.content_hash}:{f.ordinal}")
                       for f in profile.fields]}
