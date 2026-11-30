
"""
ODGE Ontology Aligner V4。

V4 的主要目标不是增加候选评分，
而是增强映射决策的独立性和可审计性。

复用 V3：
- 确定性匹配
- 历史审核经验
- Embedding 检索
- 多源证据融合

新增：
- 独立决策引擎
- 标准化证据分层
- 算法版本标识

保留 V3 原有的历史冲突处理逻辑。
"""

from odge.matching.decision_engine import (
    DecisionConfig,
    DecisionEngine,
)

from odge.sir.validator import validate_sir

from .alignment_v3 import OntologyAlignerV3


class OntologyAlignerV4(OntologyAlignerV3):
    """采用独立决策层的混合本体映射引擎。"""

    def __init__(
        self,
        snapshot,
        *,
        memory=None,
        embedding_index=None,
        fusion_config=None,
        decision_config=None,
        top_k=5,
    ):

        # 初始化 V3 的候选检索和融合组件。
        super().__init__(
            snapshot,
            memory=memory,
            embedding_index=embedding_index,
            fusion_config=fusion_config,
            top_k=top_k,
        )

        # 默认继承 V3 的阈值和候选间隔配置，
        # 避免算法升级时发生无意的参数变化。
        config = decision_config or DecisionConfig(
            threshold=self.config.threshold,
            margin=self.config.margin,
            medium_threshold=max(
                0.80, self.config.threshold
            ),
            high_threshold=max(
                0.95, self.config.threshold
            ),
        )

        # 当前融合层已经使用 threshold 计算
        # decision_eligible，因此两个阈值必须一致。
        if (
            config.threshold != self.config.threshold
            or config.margin != self.config.margin
        ):
            raise ValueError(
                "Fusion and decision thresholds must match"
            )

        self.decision_engine = DecisionEngine(config)

    def _decide(self, ranked):
        """
        替换 V3 内部决策函数。

        V3 的 align 方法会动态调用此函数，
        因此无需复制整个 V3 推理流程。
        """

        decision = self.decision_engine.decide(
            ranked
        )

        return (
            decision.status,
            decision.concept_id,
        )

    def align(
        self,
        field,
        semantic,
        **scope,
    ):
        """
        执行 V4 本体映射。

        输入输出继续使用现有 SIR 协议，
        不改变数据库结构和 API 数据格式。
        """

        # 复用 V3 完整流程。
        # 其中候选决策会调用 V4 的 _decide 方法。
        result = super().align(
            field,
            semantic,
            **scope,
        )

        # 更新算法版本，方便后续审计和评测对比。
        provenance = result.provenance.model_copy(
            update={
                "algorithm_version": "alignment-0.4.0"
            }
        )

        result = result.model_copy(
            update={
                "provenance": provenance,
                "review_required": True,
            }
        )

        # 输出前重新验证 SIR 的一致性。
        validate_sir(
            result,
            self.snapshot,
        )

        return result
