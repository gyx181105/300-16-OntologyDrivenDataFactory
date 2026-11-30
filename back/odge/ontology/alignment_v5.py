
"""
ODGE Ontology Aligner V5。

V5 第一阶段采用 LLM Fallback 架构：

1. 优先执行现有 V4 确定性算法。
2. 保留 V4 已经产生的映射建议。
3. 对 UNMAPPED 字段调用大模型辅助推理。
4. AMBIGUOUS 字段继续保留人工审核。
5. 将合法模型结果转换为标准 SIR。
6. 所有映射建议必须人工审核。

本模块属于实验算法，
尚未替换正式生产治理流程。
"""

from odge.ontology.alignment_v4 import (
    OntologyAlignerV4,
)

from odge.semantic.type_system import (
    SemanticType,
)

from odge.sir.models import ConceptCandidate
from odge.sir.types import MappingStatus
from odge.sir.validator import validate_sir


class OntologyAlignerV5:
    """模型增强型本体映射适配器。"""

    def __init__(
        self,
        snapshot,
        predictions=None,
        *,
        baseline=None,
    ):

        self.snapshot = snapshot

        # 复用现有 V4 算法。
        self.baseline = (
            baseline
            or OntologyAlignerV4(snapshot)
        )

        # 批量模型结果由外部推理器预先生成，
        # align 方法内部不执行网络请求。
        self.predictions = dict(
            predictions or {}
        )

        self.concepts = {
            item.concept_id: item
            for item in snapshot.concepts
        }

        self.statistics = {
            "baseline_preserved": 0,
            "llm_proposed": 0,
            "llm_semantic_only": 0,
            "llm_rejected": 0,
            "llm_missing": 0,
        }

    def align(
        self,
        field,
        semantic,
        **scope,
    ):
        """执行 V5 单字段映射。"""

        # 第一步：执行原有确定性算法。
        result = self.baseline.align(
            field,
            semantic,
            **scope,
        )

        # 第二步：保留已有建议和歧义结果。
        # 大模型不得覆盖确定性算法发现的冲突。
        if result.status != MappingStatus.UNMAPPED:

            self.statistics[
                "baseline_preserved"
            ] += 1

            return result

        prediction = self.predictions.get(
            scope["field_id"]
        )

        if prediction is None:

            self.statistics[
                "llm_missing"
            ] += 1

            return result

        # 防止批量结果发生字段串联。
        if prediction.field_id != scope["field_id"]:

            self.statistics[
                "llm_rejected"
            ] += 1

            return result

        # 第三步：检查原有确定性语义。
        # 本轮采用保守策略：
        # 已知语义发生冲突时不自动覆盖。
        if (
            result.semantic_type
            != SemanticType.UNKNOWN
            and prediction.semantic_type
            != result.semantic_type
        ):

            self.statistics[
                "llm_rejected"
            ] += 1

            return result

        if prediction.uncertainty == "high":

            self.statistics[
                "llm_rejected"
            ] += 1

            return result

        # 记录模型增强算法版本。
        provenance = result.provenance.model_copy(
            update={
                "algorithm_version":
                    "alignment-0.5.0-llm"
            }
        )

        # 第四步：处理只有语义识别，
        # 但没有本体概念映射的情况。
        if prediction.concept_id is None:

            if (
                prediction.semantic_type
                == SemanticType.UNKNOWN
            ):
                return result

            # 保留原有候选时可能存在旧语义证据，
            # 因此语义变化时清空旧候选，
            # 避免产生不一致的 SIR。
            candidates = (
                result.concept_candidates
                if prediction.semantic_type
                == result.semantic_type
                else []
            )

            updated = result.model_copy(
                update={
                    "semantic_type":
                        prediction.semantic_type,

                    "concept_candidates":
                        candidates,

                    "provenance":
                        provenance,

                    "review_required": True,
                }
            )

            validate_sir(
                updated,
                self.snapshot,
            )

            self.statistics[
                "llm_semantic_only"
            ] += 1

            return updated

        # 第五步：重新验证本体概念。
        # 不依赖上游模型验证器作为唯一安全边界。
        concept = self.concepts.get(
            prediction.concept_id
        )

        if (
            concept is None
            or prediction.semantic_type
            != concept.semantic_type
            or (
                concept.physical_types
                and field.inferred_type
                not in concept.physical_types
            )
        ):

            self.statistics[
                "llm_rejected"
            ] += 1

            return result

        # 第六步：构造模型辅助候选。
        #
        # 这里的 0.80 / 0.65 是实验性策略评分，
        # 不是 DeepSeek 的真实正确概率。
        #
        # 当前不进行 V3 的概率式融合，
        # 避免未经校准的模型分数被过度放大。
        score = (
            0.80
            if prediction.uncertainty == "low"
            else 0.65
        )

        candidate = ConceptCandidate(
            concept_id=concept.concept_id,
            score=score,

            evidence={
                "llm_semantic": 1.0,
                "physical_compatible": 1.0,
                "ontology_compatible": 1.0,
                "decision_eligible": 1.0,
            },

            violations=[],
        )

        # 第七步：复用 V4 独立决策引擎。
        decision = (
            self.baseline.decision_engine.decide(
                [candidate]
            )
        )

        if decision.status != MappingStatus.PROPOSED:

            self.statistics[
                "llm_rejected"
            ] += 1

            return result

        # 第八步：构造最终 SIR。
        # 当前只记录模型提出的一个候选，
        # 不虚构模型没有提供的其他候选。
        updated = result.model_copy(
            update={
                "semantic_type":
                    prediction.semantic_type,

                "concept_candidates":
                    [candidate],

                "proposed_concept_id":
                    decision.concept_id,

                "status":
                    decision.status,

                "provenance":
                    provenance,

                "review_required": True,
            }
        )

        validate_sir(
            updated,
            self.snapshot,
        )

        self.statistics[
            "llm_proposed"
        ] += 1

        return updated
