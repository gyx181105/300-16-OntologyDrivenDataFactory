
"""
ODGE 独立映射决策引擎。

模块职责：
1. 将候选评分与最终映射决策解耦。
2. 检查本体硬约束、历史经验冲突和候选歧义。
3. 根据证据强度对映射建议进行分层。
4. 在证据不足时主动拒识。

注意：
当前评分属于启发式证据评分，
不是经过统计校准的正确概率。
任何映射建议仍然需要人工审核。
"""

from dataclasses import dataclass
from enum import StrEnum
from math import isfinite

from odge.sir.types import MappingStatus


class EvidenceLevel(StrEnum):
    """映射证据强度等级。"""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INSUFFICIENT = "insufficient"


class DecisionReason(StrEnum):
    """标准化决策原因，便于审计和前端展示。"""

    ACCEPTABLE = "acceptable"
    NO_CANDIDATES = "no_candidates"
    HARD_CONSTRAINT = "hard_constraint"
    BELOW_THRESHOLD = "below_threshold"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    SMALL_MARGIN = "small_margin"
    MEMORY_CONFLICT = "memory_conflict"
    INVALID_SCORE = "invalid_score"


@dataclass(frozen=True)
class DecisionConfig:
    """
    决策引擎配置。

    threshold:
        允许产生映射建议的最低评分。

    margin:
        第一候选与第二候选之间的最小评分差。

    high_threshold / medium_threshold:
        证据强度分层阈值。
    """

    threshold: float = 0.60
    margin: float = 0.08

    high_threshold: float = 0.95
    medium_threshold: float = 0.80

    def __post_init__(self):

        values = (
            self.threshold,
            self.margin,
            self.high_threshold,
            self.medium_threshold,
        )

        # 防止 NaN、Infinity 或非法阈值进入决策流程。
        if any(
            not isfinite(v) or not 0 <= v <= 1
            for v in values
        ):
            raise ValueError("Invalid decision thresholds")

        if not (
            0 < self.threshold
            <= self.medium_threshold
            <= self.high_threshold
            <= 1
        ):
            raise ValueError("Invalid threshold ordering")


@dataclass(frozen=True)
class DecisionResult:
    """结构化决策结果，不包含自动审批权限。"""

    status: MappingStatus
    concept_id: str | None
    score: float
    margin: float | None

    evidence_level: EvidenceLevel
    reason: DecisionReason

    review_required: bool = True


class DecisionEngine:
    """独立于候选检索器和融合算法的决策层。"""

    def __init__(
        self,
        config: DecisionConfig | None = None,
    ):
        self.config = config or DecisionConfig()

    def evidence_level(
        self,
        score: float,
    ) -> EvidenceLevel:
        """根据评分划分证据等级。"""

        if score >= self.config.high_threshold:
            return EvidenceLevel.HIGH

        if score >= self.config.medium_threshold:
            return EvidenceLevel.MEDIUM

        if score >= self.config.threshold:
            return EvidenceLevel.LOW

        return EvidenceLevel.INSUFFICIENT

    @staticmethod
    def _reject(
        reason: DecisionReason,
        *,
        score: float = 0.0,
        margin: float | None = None,
        ambiguous: bool = False,
    ) -> DecisionResult:
        """统一构造拒识或歧义结果。"""

        return DecisionResult(
            status=(
                MappingStatus.AMBIGUOUS
                if ambiguous
                else MappingStatus.UNMAPPED
            ),
            concept_id=None,
            score=score,
            margin=margin,
            evidence_level=EvidenceLevel.INSUFFICIENT,
            reason=reason,
        )

    def decide(
        self,
        candidates,
        *,
        memory_conflict: bool = False,
    ) -> DecisionResult:
        """
        根据候选集合产生最终决策。

        candidates:
            ConceptCandidate 对象集合。

        memory_conflict:
            历史审核经验是否与确定性映射发生冲突。

        返回：
            DecisionResult，包含状态、原因、评分和等级。
        """

        candidates = list(candidates)

        # 第一步：历史经验冲突具有较高拒识优先级。
        # 不允许仅依靠更高的融合评分掩盖冲突。
        if memory_conflict:
            return self._reject(
                DecisionReason.MEMORY_CONFLICT,
                ambiguous=True,
            )

        if not candidates:
            return self._reject(
                DecisionReason.NO_CANDIDATES
            )

        # 第二步：检查评分是否合法。
        # 非法评分不能参与排序。
        if any(
            not isfinite(c.score)
            or not 0 <= c.score <= 1
            for c in candidates
        ):
            return self._reject(
                DecisionReason.INVALID_SCORE
            )

        # 第三步：过滤违反本体硬约束的候选。
        compatible = [
            c for c in candidates
            if not c.violations
        ]

        if not compatible:
            return self._reject(
                DecisionReason.HARD_CONSTRAINT
            )

        # 第四步：确定性排序。
        # 当评分相同时使用 concept_id 保证结果可复现。
        compatible.sort(
            key=lambda c: (
                -c.score,
                c.concept_id,
            )
        )

        first = compatible[0]

        gap = None

        if len(compatible) > 1:
            gap = (
                first.score
                - compatible[1].score
            )

        # 第五步：最低评分门控。
        if first.score < self.config.threshold:
            return self._reject(
                DecisionReason.BELOW_THRESHOLD,
                score=first.score,
                margin=gap,
            )

        # 第六步：检查融合引擎是否认可证据充分性。
        # 缺失 decision_eligible 时采用保守拒识策略。
        if first.evidence.get(
            "decision_eligible", 0.0
        ) != 1.0:
            return self._reject(
                DecisionReason.INSUFFICIENT_EVIDENCE,
                score=first.score,
                margin=gap,
            )

        # 第七步：候选歧义检测。
        # 即使最高分超过阈值，也不能忽略接近的第二候选。
        if gap is not None and (
            gap < self.config.margin
            or gap == 0
        ):
            return self._reject(
                DecisionReason.SMALL_MARGIN,
                score=first.score,
                margin=gap,
                ambiguous=True,
            )

        # 第八步：输出映射建议。
        # PROPOSED 仅代表建议，不代表人工审批通过。
        return DecisionResult(
            status=MappingStatus.PROPOSED,
            concept_id=first.concept_id,
            score=first.score,
            margin=gap,
            evidence_level=self.evidence_level(
                first.score
            ),
            reason=DecisionReason.ACCEPTABLE,
            review_required=True,
        )
