"""复用已审核、同项目同本体版本且无冲突的历史映射。"""
from odge.evolution.reviewed_memory import build_memory, normalize
from .contracts import Evidence

def collect_memory(records, project_id, snapshot, field):
    hint = build_memory(records, project_id, snapshot).get((normalize(field.name), field.physical_type))
    if hint is None:
        return []
    return [Evidence(concept_id=hint["concept_id"], channel="memory", support=1.,
                     source="review:" + ",".join(hint["feedback_ids"]))]
