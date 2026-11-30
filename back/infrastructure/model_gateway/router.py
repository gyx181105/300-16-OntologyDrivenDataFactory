"""保守模型路由：主模型不确定时调用专家，不自动执行治理。"""
from odge.semantic.reasoner_v2 import reason

def route_reasoning(gateway, field, concepts):
    primary = reason(gateway.reason_semantic, field, concepts)
    if primary.uncertainty == "low" and primary.concept_id is not None:
        return primary, "semantic_llm"
    expert = reason(gateway.reason_expert, field, concepts)
    if expert.uncertainty == "low" and (primary.concept_id is None or
        (primary.concept_id == expert.concept_id and primary.semantic_type == expert.semantic_type)):
        return expert, "expert_llm"
    return primary.model_copy(update={"concept_id": None, "uncertainty": "high"}), "semantic_llm"
