"""统一内部工作流：编译、待审批、执行、质量及血缘。
审批和映射记录必须由可信应用服务提供，本模块不暴露 HTTP 接口。
"""
from dataclasses import dataclass
import pyarrow as pa
from odge.governance_ir.dag_v2 import GovernanceDAG
from odge.governance_ir.rule_compiler_v2 import compile_rules
from odge.runtime.executor_v2 import execute_v2, physical_type
from odge.runtime.lineage import table_digest
from odge.runtime.lineage_v2 import build_lineage
from odge.runtime.models import ExecutionResult
from odge.quality.report_v2 import quality_report
from .review_gate_v2 import execution_hash

@dataclass(frozen=True)
class PreparedV2:
    dag: GovernanceDAG
    field_types: tuple[tuple[str,str],...]
    columns: tuple[tuple[str,str],...]
    execution_hash: str

@dataclass(frozen=True)
class CompletedV2:
    result: ExecutionResult
    quality: dict
    lineage: dict

def prepare_v2(*,project_id,snapshot_id,table:pa.Table,ontology,policies,bindings,columns):
    if len(set(columns.values())) != len(columns) or not set(columns.values()) <= set(table.column_names):
        raise ValueError("Invalid column binding")
    if len({n.casefold() for n in table.column_names}) != len(table.column_names):
        raise ValueError("Duplicate column")
    if table.num_rows > 100000 or table.nbytes > 128*1024**2:
        raise ValueError("Runtime budget exceeded")
    types = {f:physical_type(table.schema.field(name).type) for f,name in columns.items()}
    dag,_ = compile_rules(project_id=project_id,snapshot_id=snapshot_id,input_hash=table_digest(table),
        ontology=ontology,policies=policies,bindings=bindings,field_types=types)
    if len(dag.nodes)>1000:
        raise ValueError("Runtime budget exceeded")
    return PreparedV2(dag,tuple(sorted(types.items())),tuple(sorted(columns.items())),execution_hash(dag,types,columns))

def run_v2(prepared:PreparedV2,table:pa.Table,*,trusted_approval,trusted_project_id,trusted_snapshot_id):
    types,columns = dict(prepared.field_types),dict(prepared.columns)
    if prepared.execution_hash != execution_hash(prepared.dag,types,columns):
        raise ValueError("Prepared execution mismatch")
    result = execute_v2(prepared.dag,types,columns,table,trusted_approval=trusted_approval,
        trusted_project_id=trusted_project_id,trusted_snapshot_id=trusted_snapshot_id)
    return CompletedV2(result,quality_report(result),build_lineage(prepared.dag,types,columns,result))
