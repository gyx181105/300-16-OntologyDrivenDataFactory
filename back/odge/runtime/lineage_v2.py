"""字段与算子级结构血缘，不记录原始字段值。"""
from odge.governance_ir.compiler_v2 import compile_dag
from odge.orchestrator.review_gate_v2 import execution_hash
from .lineage import table_digest

def build_lineage(dag, field_types, columns, result):
    compiled = compile_dag(dag,field_types)
    if result.plan_hash != execution_hash(dag,field_types,columns) or result.input_hash != dag.input_hash:
        raise ValueError("Execution lineage mismatch")
    if result.output_hash != table_digest(result.processed):
        raise ValueError("Output digest mismatch")
    if [o.rule_id for o in result.outcomes] != [n.node_id for n in compiled.nodes]:
        raise ValueError("Execution node mismatch")
    return {"project_id":dag.project_id,"snapshot_id":dag.snapshot_id,
        "ontology_id":dag.ontology_id,"ontology_version":dag.ontology_version,
        "policy_version":dag.policy_version,"plan_hash":compiled.plan_hash,
        "execution_hash":result.plan_hash,"input_hash":result.input_hash,
        "output_hash":result.output_hash,"quarantine_hash":table_digest(result.quarantine),
        "fields":[{"field_id":f,"physical_name":columns[f],"input_type":field_types[f],
                   "output_type":t} for f,t in compiled.output_types],
        "nodes":[{"node_id":n.node_id,"field_id":n.operator.field_id,"concept_id":n.concept_id,
                  "review_id":n.review_id,"operator":n.operator.kind,"depends_on":list(n.depends_on),
                  "failed_count":len(set(o.failed_rows))}
                 for n,o in zip(compiled.nodes,result.outcomes,strict=True)]}
