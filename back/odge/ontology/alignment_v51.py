
"""
ODGE V5.1 双通道本体映射适配器。

设计原则：
1. 保留 V4 和 V5 原有算法。
2. 将双通道结果转换为兼容 V5 的内部协议。
3. 语义分类与本体映射分别决策。
4. 不因本体拒识而删除合法语义。
5. 保留所有人工审核要求。
6. 不修改现有 SIR 数据结构。

当前实现属于实验性算法适配层，
尚未接入正式治理 API。
"""

from collections import Counter

from odge.ontology.alignment_v4 import (
    OntologyAlignerV4,
)

from odge.ontology.alignment_v5 import (
    OntologyAlignerV5,
)

from odge.semantic.llm_reasoner import (
    SemanticPrediction,
)

from odge.semantic.type_system import (
    SemanticType,
    DEFAULT_TYPES,
)

from odge.sir.types import MappingStatus

from odge.sir.validator import validate_sir


class OntologyAlignerV51:
    """
    双通道语义增强型本体映射引擎。

    通过组合 V4 和 V5 实现，
    避免复制整个候选评分与决策流程。
    """

    def __init__(
        self,
        snapshot,
        predictions=None,
        *,
        baseline=None,
    ):

        self.snapshot = snapshot

        self.baseline = (
            baseline
            or OntologyAlignerV4(snapshot)
        )

        self.predictions = dict(
            predictions or {}
        )

        self.concepts = {
            item.concept_id: item
            for item in snapshot.concepts
        }

        self.type_definitions = {
            item.kind: item
            for item in DEFAULT_TYPES
        }

        self.statistics = Counter()

        # 记录字段级决策原因。
        # 当前只保存在本次运行内存中，
        # 后续再接入持久化审计体系。
        self.decision_trace = {}

    def _adapt_prediction(
        self,
        field,
        prediction,
    ) -> SemanticPrediction | None:
        """
        将双通道输出转换为 V5 内部协议。

        这里是 V5.1 的关键适配逻辑。

        如果语义通道可信，但本体通道拒识，
        仍然生成一个合法的 semantic-only 结果。
        """

        semantic = prediction.semantic
        ontology = prediction.ontology

        # 语义通道必须首先通过独立检查。
        if (
            semantic.uncertainty == "high"
            or semantic.semantic_type
            == SemanticType.UNKNOWN
        ):

            return None

        definition = self.type_definitions.get(
            semantic.semantic_type
        )

        # 即使上游已经验证，
        # 在算法边界仍然重新检查物理类型。
        if (
            definition is None
            or field.inferred_type
            not in definition.physical_types
        ):

            return None

        concept_id = ontology.concept_id

        # 本体高不确定性只取消本体映射，
        # 不取消通用语义。
        if ontology.uncertainty == "high":
            concept_id = None

        if concept_id is not None:

            concept = self.concepts.get(
                concept_id
            )

            # 重新执行本体硬约束。
            if (
                concept is None

                or concept.semantic_type
                != semantic.semantic_type

                or (
                    concept.physical_types
                    and field.inferred_type
                    not in concept.physical_types
                )
            ):

                concept_id = None

        # 无本体映射时，只使用语义不确定性。
        if concept_id is None:

            uncertainty = semantic.uncertainty

        # 存在本体映射时，使用更保守的
        # 两个通道不确定性组合。
        elif (
            semantic.uncertainty == "medium"
            or ontology.uncertainty == "medium"
        ):

            uncertainty = "medium"

        else:

            uncertainty = "low"

        return SemanticPrediction(
            field_id=prediction.field_id,

            semantic_type=semantic.semantic_type,

            concept_id=concept_id,

            uncertainty=uncertainty,

            reason=semantic.reason[:512],
        )

    def align(
        self,
        field,
        semantic,
        **scope,
    ):
        """执行 V5.1 双通道语义映射。"""

        # 防止字段画像和语义分类发生串联。
        if (
            field.ordinal != semantic.ordinal
            or field.name != semantic.name
        ):

            raise ValueError(
                "Field and semantic result mismatch"
            )

        field_id = scope["field_id"]

        prediction = self.predictions.get(
            field_id
        )

        adapted = None

        if (
            prediction is not None
            and prediction.field_id == field_id
        ):

            adapted = self._adapt_prediction(
                field,
                prediction,
            )

        # 复用 V5 的候选生成和 V4 决策能力。
        #
        # 由于适配后的不确定性已经区分语义
        # 和本体通道，V5 不会再因为本体
        # 拒识而错误丢弃通用语义。
        adapter = OntologyAlignerV5(
            self.snapshot,

            predictions=(
                {field_id: adapted}
                if adapted is not None
                else {}
            ),

            baseline=self.baseline,
        )

        result = adapter.align(
            field,
            semantic,
            **scope,
        )

        # 累计 V5 内部决策统计。
        self.statistics.update({
            key: value
            for key, value
            in adapter.statistics.items()
            if value
        })

        # 根据实际算法行为记录决策原因。
        if adapter.statistics[
            "baseline_preserved"
        ]:

            reason = "baseline_preserved"

        elif prediction is None:

            reason = "model_prediction_missing"

        elif adapted is None:

            reason = "semantic_channel_rejected"

        elif adapter.statistics[
            "llm_rejected"
        ]:

            reason = "model_conflict_or_rejected"

        elif adapter.statistics[
            "llm_proposed"
        ]:

            reason = "model_ontology_proposed"

        elif adapter.statistics[
            "llm_semantic_only"
        ]:

            reason = "semantic_only_accepted"

        else:

            reason = "no_model_change"

        # 记录双通道决策证据。
        self.decision_trace[field_id] = {
            "field_id": field_id,

            "field_name": field.name,

            "decision_reason": reason,

            "semantic_type": str(
                result.semantic_type
            ),

            "concept_id":
                result.proposed_concept_id,

            "status": str(
                result.status
            ),

            "prediction": (
                prediction.model_dump(mode="json")
                if prediction is not None
                else None
            ),
        }

        # 只有真正接受模型增强的结果，
        # 才标记为 V5.1 模型算法版本。
        if reason in {
            "model_ontology_proposed",
            "semantic_only_accepted",
        }:

            provenance = (
                result.provenance.model_copy(
                    update={
                        "algorithm_version":
                            "alignment-0.5.1-dual"
                    }
                )
            )

            result = result.model_copy(
                update={
                    "provenance": provenance,
                    "review_required": True,
                }
            )

        # 最终仍然通过现有 SIR 校验器。
        validate_sir(
            result,
            self.snapshot,
        )

        return result
