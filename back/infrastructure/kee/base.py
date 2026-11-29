from typing import Protocol
from odge.ontology.concepts import OntologySnapshot

class KnowledgeProvider(Protocol):
    def get_snapshot(self, ontology_id: str, version: str) -> OntologySnapshot: ...
