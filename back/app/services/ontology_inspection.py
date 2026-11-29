"""Version-pinned local ontology reads and read-only SIR proposals."""
import re
from odge.ontology.concepts import OntologySnapshot
from odge.ontology.alignment import OntologyAligner
from odge.matching.retriever import ConceptRetriever
from odge.semantic.classifier import SemanticClassifier
from odge.context.builder import build_graph
from odge.context.features import context_features
from app.services.inspection import inspect_snapshot

def load_ontology(config, project):
    if config.provider != "local":
        raise NotImplementedError("KEE transport not configured")
    ontology_id = project.ontology_id or config.ontology_id
    version = project.ontology_version or config.ontology_version
    if not all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", s) for s in (ontology_id, version)):
        raise ValueError("Invalid ontology identifier")
    root = config.local_path.resolve()
    path = (root / ontology_id / (version + ".json")).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Invalid ontology path")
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
