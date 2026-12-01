"""将可信审核服务提供的映射及显式策略编译为待审批 DAG。
本模块不认证审核人；调用方必须从可信持久化审核记录构造绑定。
"""
import logging

from pydantic import BaseModel, ConfigDict, Field
from odge.ontology.concepts import OntologySnapshot
from .ontology_rules_v2 import PolicySnapshot
from .dag_v2 import GovernanceDAG, GovernanceNode
from .operators_v2 import Normalize, Cast, Validate, Unique, AcceptedValues, Mask
from .registry_v2 import output_type
from .compiler_v2 import compile_dag

log = logging.getLogger("odge.gir.compiler")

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
    log.info(
        "compile_rules start project=%s snapshot=%s ontology=%s@%s bindings=%s policies=%s",
        project_id, snapshot_id, ontology.ontology_id, ontology.version,
        len(bindings), len(policies.policies),
    )
    if (policies.ontology_id, policies.ontology_version) != scope:
        log.error(
            "policy ontology mismatch policy=%s@%s ontology=%s@%s",
            policies.ontology_id, policies.ontology_version, *scope,
        )
        raise ValueError("Policy ontology mismatch")
    concepts = {c.concept_id:c for c in ontology.concepts}
    rules = {p.concept_id:p for p in policies.policies}
    if not rules.keys() <= concepts.keys():
        unknown = sorted(rules.keys() - concepts.keys())
        log.error("unknown policy concepts=%s", unknown[:20])
        raise ValueError(f"Unknown policy concept: {', '.join(unknown[:5])}")
    if len({b.field_id for b in bindings}) != len(bindings):
        log.error("duplicate reviewed field among %s bindings", len(bindings))
        raise ValueError("Duplicate reviewed field")
    nodes = []
    skipped = 0
    for b in sorted(bindings,key=lambda x:x.field_id):
        if (b.project_id,b.snapshot_id,b.ontology_id,b.ontology_version) != (project_id,snapshot_id,*scope):
            log.error(
                "review scope mismatch field=%s review=%s got=(%s,%s,%s,%s) want=(%s,%s,%s,%s)",
                b.field_id, b.review_id,
                b.project_id, b.snapshot_id, b.ontology_id, b.ontology_version,
                project_id, snapshot_id, *scope,
            )
            raise ValueError(
                f"Review scope mismatch: field={b.field_id} review={b.review_id}"
            )
        if b.field_id not in field_types or b.concept_id not in concepts:
            log.error(
                "unknown reviewed field/concept field=%s concept=%s field_known=%s concept_known=%s",
                b.field_id, b.concept_id,
                b.field_id in field_types, b.concept_id in concepts,
            )
            raise ValueError(
                f"Unknown reviewed field or concept: field={b.field_id} concept={b.concept_id}"
            )
        physical = field_types[b.field_id]
        allowed = concepts[b.concept_id].physical_types
        allowed_set = {str(x) for x in allowed} if allowed else set()
        # 审核通过后以表内实际物理类型为准；概念目录类型仅作提示，不阻断治理。
        # 常见于 CSV 全 string，而概念预设为 integer/datetime。
        if allowed_set and physical not in allowed_set:
            log.warning(
                "physical type catalog mismatch (using table type) field=%s concept=%s "
                "physical=%s catalog=%s review=%s",
                b.field_id, b.concept_id, physical, sorted(allowed_set), b.review_id,
            )
        p = rules.get(b.concept_id)
        if p is None:
            skipped += 1
            log.debug("skip binding without policy field=%s concept=%s", b.field_id, b.concept_id)
            continue
        if p.active_fields is not None and b.field_id not in p.active_fields:
            skipped += 1
            log.debug(
                "skip field outside active_fields field=%s concept=%s",
                b.field_id, b.concept_id,
            )
            continue
        ops = []
        if p.normalize:
            ops.append(Normalize(field_id=b.field_id,mode=p.normalize))
        if p.cast:
            ops.append(Cast(field_id=b.field_id,target=p.cast))
        current = physical
        for op in ops:
            current = output_type(op,current)
        if p.required and (p.required_fields is None or b.field_id in p.required_fields):
            ops.append(Validate(field_id=b.field_id,check="non_blank" if current=="string" else "not_null"))
        # unique_fields 限定字段级去重，避免同概念下姓名/诊断等被误加 UNIQUE。
        if p.unique and (p.unique_fields is None or b.field_id in p.unique_fields):
            ops.append(Unique(field_id=b.field_id))
        if p.accepted_values:
            ops.append(AcceptedValues(field_id=b.field_id, values=p.accepted_values))
        if p.redact:
            ops.append(Mask(field_id=b.field_id))
        if not ops:
            skipped += 1
            continue
        log.info(
            "compile field=%s concept=%s physical=%s ops=%s unique=%s required=%s",
            b.field_id, b.concept_id, physical,
            [op.kind for op in ops], bool(p.unique), bool(p.required),
        )
        previous = ()
        for op in ops:
            key = f"n{len(nodes)+1}"
            nodes.append(GovernanceNode(node_id=key,concept_id=b.concept_id,depends_on=previous,
                operator=op,review_id=b.review_id))
            previous = (key,)
    dag = GovernanceDAG(project_id=project_id,snapshot_id=snapshot_id,input_hash=input_hash,
        ontology_id=scope[0],ontology_version=scope[1],policy_version=policies.policy_version,nodes=tuple(nodes))
    log.info(
        "compile_rules done nodes=%s skipped_no_policy=%s policy_version=%s",
        len(nodes), skipped, policies.policy_version,
    )
    return dag, compile_dag(dag,field_types)
