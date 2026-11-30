"""Experimental V2: token retrieval and unique compatible alias back-inference."""
from odge.semantic.encoder import normalize
from odge.semantic.models import SemanticCandidate
from odge.semantic.type_system import SemanticType
from odge.matching.field_normalizer import token_key
from odge.matching.retriever_v2 import ConceptRetrieverV2
from .alignment import OntologyAligner

class OntologyAlignerV2(OntologyAligner):
    def __init__(self,snapshot,**kwargs):
        super().__init__(ConceptRetrieverV2(snapshot),**kwargs)

    def align(self,field,semantic,**scope):
        # Only infer from a unique compatible alias; never override known semantics.
        key=token_key(field.name)
        ids=self.retriever.aliases.get(normalize(field.name),set()) | self.retriever.tokens.get(key,set())
        compatible=[self.retriever.concepts[i] for i in ids
                    if not self.retriever.concepts[i].physical_types or field.inferred_type in self.retriever.concepts[i].physical_types]
        if semantic.kind==SemanticType.UNKNOWN and len(compatible)==1:
            c=compatible[0]
            semantic=semantic.model_copy(update={"kind":c.semantic_type,"reason":"ontology_alias_back_inference",
                "candidates":[SemanticCandidate(kind=c.semantic_type,score=.85,evidence={"ontology_alias":1.0})]+
                [x for x in semantic.candidates if x.kind!=c.semantic_type]})
        # Reuse V1 hard constraints and provenance; score token aliases separately.
        from odge.ontology.constraints import violations
        from odge.matching.scoring import score_concept
        from odge.sir.models import ConceptCandidate,SemanticField
        from odge.sir.types import MappingStatus
        from odge.sir.provenance import Provenance
        from odge.sir.validator import validate_sir
        ranked=[]
        for c in self.retriever.retrieve(field.name,semantic.kind):
            base=score_concept(field,semantic,c)
            token=float(bool(key) and any(token_key(a)==key for a in (c.label,*c.aliases)))
            evidence={**base.evidence,"token_alias":token}
            score=max(base.score,.65*token+.25*base.evidence["semantic"]+.10*base.evidence["physical"])
            ranked.append(ConceptCandidate(concept_id=c.concept_id,score=0.0 if violations(field,semantic,c) else score,evidence=evidence,violations=base.violations))
        ranked.sort(key=lambda c:(-c.score,c.concept_id))
        eligible=[c for c in ranked if not c.violations and c.score>=self.threshold]
        selected=None
        status=MappingStatus.UNMAPPED
        if eligible:
            if len(ranked)>1 and ranked[0].score-ranked[1].score<self.margin:
                status=MappingStatus.AMBIGUOUS
            else:
                status,selected=MappingStatus.PROPOSED,eligible[0].concept_id
        snapshot=self.retriever.snapshot
        result=SemanticField(field_id=scope["field_id"],source_id=scope["source_id"],table_id=scope["table_id"],
            ordinal=field.ordinal,physical_name=field.name,physical_type=field.inferred_type,
            semantic_type=semantic.kind,concept_candidates=ranked[:self.top_k],proposed_concept_id=selected,status=status,
            provenance=Provenance(snapshot_id=scope["snapshot_id"],profile_ref=scope["profile_ref"],ontology_id=snapshot.ontology_id,
                ontology_version=snapshot.version,algorithm_version="alignment-0.2.0",type_system_version=semantic.type_system_version))
        validate_sir(result,snapshot)
        return result
