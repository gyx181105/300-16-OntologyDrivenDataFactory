"""Indexed exact aliases and semantic buckets; bounded candidate output."""
from collections import defaultdict
from odge.semantic.encoder import normalize
from odge.semantic.type_system import SemanticType
from . import scoring  # shared lexical scoring
from odge.ontology.concepts import Concept, OntologySnapshot

class ConceptRetriever:
    def __init__(self, snapshot: OntologySnapshot):
        self.snapshot = snapshot
        self.aliases = defaultdict(set)
        self.types = defaultdict(set)
        self.concepts = {c.concept_id: c for c in snapshot.concepts}
        for c in snapshot.concepts:
            self.types[c.semantic_type].add(c.concept_id)
            for label in (c.label, *c.aliases):
                key = normalize(label)
                if key:
                    self.aliases[key].add(c.concept_id)

    def retrieve(self, name: str, kind: SemanticType, *, limit: int = 50) -> list[Concept]:
        if limit < 1:
            raise ValueError("Positive retrieval limit required")
        exact = self.aliases.get(normalize(name), set())
        ids = exact | (self.types.get(kind, set()) if kind != SemanticType.UNKNOWN else set())
        return [self.concepts[i] for i in sorted(ids, key=lambda i: (i not in exact, i))[:limit]]
