"""静态编译：拓扑排序、字段依赖与类型检查。输出不可执行的审核计划。"""
import hashlib
import heapq
import json
from collections import defaultdict
from dataclasses import dataclass
from .dag_v2 import GovernanceDAG, GovernanceNode

@dataclass(frozen=True)
class CompiledPlan:
    plan_hash: str
    nodes: tuple[GovernanceNode, ...]
    output_types: tuple[tuple[str,str], ...]
    review_required: bool = True

def compile_dag(dag: GovernanceDAG, field_types: dict[str,str]) -> CompiledPlan:
    nodes = {n.node_id:n for n in dag.nodes}
    if len(nodes) != len(dag.nodes):
        raise ValueError("Duplicate node ID")
    children = defaultdict(list)
    degree = {}
    for n in dag.nodes:
        deps = set(n.depends_on)
        if len(deps) != len(n.depends_on) or not deps <= nodes.keys() or n.node_id in deps:
            raise ValueError("Invalid dependency")
        degree[n.node_id] = len(deps)
        for dep in deps:
            children[dep].append(n.node_id)
    ready = [key for key,value in degree.items() if value == 0]
    heapq.heapify(ready)
    ordered = []
    types = dict(field_types)
    last = {}
    while ready:
        key = heapq.heappop(ready)
        node = nodes[key]
        op = node.operator
        field = op.field_id
        if field not in types:
            raise ValueError("Unknown field")
        # 同字段算子必须显式串联，禁止依赖隐式排序。
        if field in last and last[field] not in node.depends_on:
            raise ValueError("Missing explicit field dependency")
        if op.kind in ("NORMALIZE","MASK") or (op.kind == "VALIDATE" and op.check == "non_blank"):
            if types[field] != "string":
                raise ValueError("Operator requires string")
        if op.kind == "CAST":
            types[field] = op.target
        last[field] = key
        ordered.append(node)
        for child in children[key]:
            degree[child] -= 1
            if degree[child] == 0:
                heapq.heappush(ready, child)
    if len(ordered) != len(nodes):
        raise ValueError("Cyclic governance DAG")
    payload = {"dag":dag.model_dump(mode="json"),"input_types":field_types,"compiler":"2.0.0"}
    digest = hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
    return CompiledPlan(digest,tuple(ordered),tuple(sorted(types.items())))
