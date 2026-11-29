"""In-memory version-pinned knowledge provider; defensive copies."""
from collections.abc import Iterable
from odge.ontology.concepts import OntologySnapshot

class LocalKnowledgeProvider:
    def __init__(self, snapshots: Iterable[OntologySnapshot]):
        self._snapshots = {}
        for s in snapshots:
            key = (s.ontology_id, s.version)
            if key in self._snapshots:
                raise ValueError("Duplicate ontology version")
            self._snapshots[key] = s.model_dump_json()

    def get_snapshot(self, ontology_id: str, version: str) -> OntologySnapshot:
        return OntologySnapshot.model_validate_json(self._snapshots[(ontology_id, version)])
