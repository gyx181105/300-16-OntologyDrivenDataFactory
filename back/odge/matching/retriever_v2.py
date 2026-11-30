from collections import defaultdict
from odge.semantic.encoder import normalize
from .field_normalizer import token_key
from .retriever import ConceptRetriever

class ConceptRetrieverV2(ConceptRetriever):
    def __init__(self,snapshot):
        super().__init__(snapshot)
        self.tokens=defaultdict(set)
        for c in snapshot.concepts:
            for label in (c.label,*c.aliases):
                key=token_key(label)
                if key:
                    self.tokens[key].add(c.concept_id)

    def retrieve(self,name,kind,*,limit=50):
        if limit<1:
            raise ValueError("Positive retrieval limit required")
        exact=self.aliases.get(normalize(name),set())
        expanded=self.tokens.get(token_key(name),set())
        semantic=self.types.get(kind,set()) if kind!="unknown" else set()
        ids=exact|expanded|semantic
        return [self.concepts[i] for i in sorted(ids,key=lambda i:(i not in exact,i not in expanded,i))[:limit]]
