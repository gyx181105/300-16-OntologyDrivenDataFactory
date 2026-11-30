"""执行已保存计划，不接受客户端提供的 DAG 或审批记录。"""
from odge.governance_ir.dag_v2 import GovernanceDAG
from odge.orchestrator.workflow_v2 import PreparedV2, run_v2
from odge.orchestrator.review_gate_v2 import ApprovalV2
from odge.runtime.executor_v2 import physical_type
from app.services.publishing import publish_result

def execute_saved(*, preview, approval_json, table, project_id, dataset_id, job_id, root):
    dag = GovernanceDAG.model_validate(preview["dag"])
    columns = preview["columns"]
    types = {f:physical_type(table.schema.field(name).type) for f,name in columns.items()}
    prepared = PreparedV2(dag,tuple(sorted(types.items())),tuple(sorted(columns.items())),preview["execution_hash"])
    completed = run_v2(prepared,table,trusted_approval=ApprovalV2.model_validate_json(approval_json),
        trusted_project_id=project_id,trusted_snapshot_id=dataset_id)
    artifacts = publish_result(root,job_id,completed.result)
    return {"quality":completed.quality,"lineage":completed.lineage,"publication":artifacts}
