"""将可信审核服务提供的映射及显式策略编译为待审批 DAG。
本模块不认证审核人；调用方必须从可信持久化审核记录构造绑定。
"""
from pydantic import BaseModel, ConfigDict, Field
from odge.ontology.concepts import OntologySnapshot
from .ontology_rules_v2 import PolicySnapshot
from .dag_v2 import GovernanceDAG, GovernanceNode
from .operators_v2 import Normalize, Cast, Validate, Mask
from .registry_v2 import output_type
from .compiler_v2 import compile_dag

class ReviewedBinding(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    project_id: str
    snapshot_id: str
    ontology_id: str
    ontology_version: str
    field_id: str = Field(min_length=1)
    concept_id: str = Field(min_length=1)
    review_id: str = Field(min_length=1)

def compile_rules(*, project_id, snapshot_id, input_hash, ontology: OntologySnapshot,
                  policies: PolicySnapshot, bindings: list[ReviewedBinding], field_types: dict[str,str]):
    scope = (ontology.ontology_id, ontology.version)
    if (policies.ontology_id, policies.ontology_version) != scope:
        raise ValueError("Policy ontology mismatch")
    concepts = {c.concept_id:c for c in ontology.concepts}
    rules = {p.concept_id:p for p in policies.policies}
    if not rules.keys() <= concepts.keys():
        raise ValueError("Unknown policy concept")
    if len({b.field_id for b in bindings}) != len(bindings):
        raise ValueError("Duplicate reviewed field")
    nodes = []
    for b in sorted(bindings,key=lambda x:x.field_id):
        if (b.project_id,b.snapshot_id,b.ontology_id,b.ontology_version) != (project_id,snapshot_id,*scope):
            raise ValueError("Review scope mismatch")
        if b.field_id not in field_types or b.concept_id not in concepts:
            raise ValueError("Unknown reviewed field or concept")
        physical = field_types[b.field_id]
        allowed = concepts[b.concept_id].physical_types
        if allowed and physical not in {str(x) for x in allowed}:
            raise ValueError("Reviewed physical type mismatch")
        p = rules.get(b.concept_id)
        if p is None:
            continue
        ops = []
        if p.normalize:
            ops.append(Normalize(field_id=b.field_id,mode=p.normalize))
        if p.cast:
            ops.append(Cast(field_id=b.field_id,target=p.cast))
        current = physical
        for op in ops:
            current = output_type(op,current)
        if p.required:
            ops.append(Validate(field_id=b.field_id,check="non_blank" if current=="string" else "not_null"))
        if p.redact:
            ops.append(Mask(field_id=b.field_id))
        previous = ()
        for op in ops:
            key = f"n{len(nodes)+1}"
            nodes.append(GovernanceNode(node_id=key,concept_id=b.concept_id,depends_on=previous,
                operator=op,review_id=b.review_id))
            previous = (key,)
    dag = GovernanceDAG(project_id=project_id,snapshot_id=snapshot_id,input_hash=input_hash,
        ontology_id=scope[0],ontology_version=scope[1],policy_version=policies.policy_version,nodes=tuple(nodes))
    return dag, compile_dag(dag,field_types)
