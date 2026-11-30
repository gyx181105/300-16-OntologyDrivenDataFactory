
"""
ODGE 决策引擎和历史经验模块测试。

重点验证：
1. 本体硬约束不能被高评分绕过。
2. 候选之间存在歧义时必须拒绝自动选择。
3. 历史审核经验不能跨项目、跨本体版本使用。
4. 冲突的历史审核经验不能直接复用。
5. 当前评测快照的标签可以被排除。

使用真实 Feedback 数据模型，
但测试记录全部为人工构造。
"""

from datetime import datetime, timezone

import pytest

from odge.matching.decision_engine import (
    DecisionConfig,
    DecisionEngine,
    DecisionReason,
    EvidenceLevel,
)

from odge.matching.memory_matcher import (
    MappingMemoryMatcher,
)

from odge.evolution.models import Feedback
from odge.ontology.concepts import OntologySnapshot
from odge.sir.models import ConceptCandidate
from odge.sir.types import MappingStatus


def candidate(
    concept_id="test.concept",
    score=0.90,
    *,
    eligible=True,
    violations=None,
):
    """构造用于决策测试的候选概念。"""

    return ConceptCandidate(
        concept_id=concept_id,
        score=score,

        evidence={
            "decision_eligible": float(eligible),
        },

        violations=violations or [],
    )


# ==========================================================
# 一、独立决策引擎测试
# ==========================================================

def test_high_score_proposal():

    engine = DecisionEngine()

    result = engine.decide([
        candidate(score=0.98),
    ])

    assert result.status == MappingStatus.PROPOSED
    assert result.concept_id == "test.concept"
    assert result.evidence_level == EvidenceLevel.HIGH
    assert result.review_required is True


def test_empty_candidates():

    result = DecisionEngine().decide([])

    assert result.status == MappingStatus.UNMAPPED
    assert result.reason == DecisionReason.NO_CANDIDATES


def test_hard_constraint_blocks_high_score():

    # 即使候选评分接近1，也不能绕过硬约束。
    result = DecisionEngine().decide([
        candidate(
            score=0.99,
            violations=[
                "physical_type_incompatible"
            ],
        ),
    ])

    assert result.concept_id is None
    assert result.status == MappingStatus.UNMAPPED
    assert result.reason == DecisionReason.HARD_CONSTRAINT


def test_low_score_abstention():

    result = DecisionEngine().decide([
        candidate(score=0.40),
    ])

    assert result.status == MappingStatus.UNMAPPED
    assert result.reason == DecisionReason.BELOW_THRESHOLD


def test_insufficient_evidence():

    # 评分超过阈值，但融合层判定证据不足。
    result = DecisionEngine().decide([
        candidate(
            score=0.95,
            eligible=False,
        ),
    ])

    assert result.status == MappingStatus.UNMAPPED
    assert (
        result.reason
        == DecisionReason.INSUFFICIENT_EVIDENCE
    )


def test_ambiguous_candidates():

    # 两个候选评分差只有0.03，小于默认0.08。
    result = DecisionEngine().decide([
        candidate("test.a", 0.90),
        candidate("test.b", 0.87),
    ])

    assert result.status == MappingStatus.AMBIGUOUS
    assert result.concept_id is None
    assert result.reason == DecisionReason.SMALL_MARGIN


def test_equal_score_is_ambiguous():

    # 即使配置允许 margin=0，
    # 完全相同的评分仍然不能随意选择。
    engine = DecisionEngine(
        DecisionConfig(margin=0.0)
    )

    result = engine.decide([
        candidate("test.a", 0.95),
        candidate("test.b", 0.95),
    ])

    assert result.status == MappingStatus.AMBIGUOUS


def test_memory_conflict_has_priority():

    result = DecisionEngine().decide(
        [
            candidate("test.a", 0.99),
        ],
        memory_conflict=True,
    )

    assert result.status == MappingStatus.AMBIGUOUS
    assert result.reason == DecisionReason.MEMORY_CONFLICT


def test_violated_candidate_is_excluded():

    # 最高分候选违反约束，应先过滤，
    # 再对剩余合法候选进行决策。
    result = DecisionEngine().decide([
        candidate(
            "test.invalid",
            0.99,
            violations=["incompatible"],
        ),
        candidate(
            "test.valid",
            0.90,
        ),
    ])

    assert result.concept_id == "test.valid"
    assert result.status == MappingStatus.PROPOSED


def test_missing_evidence_is_rejected():

    item = ConceptCandidate(
        concept_id="test.a",
        score=0.99,
        evidence={},
    )

    result = DecisionEngine().decide([item])

    assert result.status == MappingStatus.UNMAPPED


def test_invalid_threshold():

    with pytest.raises(ValueError):
        DecisionConfig(
            threshold=0.95,
            medium_threshold=0.80,
        )


# ==========================================================
# 二、构造独立测试本体
# ==========================================================

@pytest.fixture
def snapshot():
    """
    创建两个物理类型兼容的测试概念。

    用于验证历史审核记录发生冲突时，
    系统不会随意选择其中一个概念。
    """

    return OntologySnapshot.model_validate({
        "ontology_id": "test",
        "version": "0.1.0",

        "concepts": [
            {
                "concept_id": "test.patient",
                "label": "患者编号",
                "aliases": ["patient_id"],
                "semantic_type": "person_identifier",
                "physical_types": ["string"],
            },
            {
                "concept_id": "test.doctor",
                "label": "医生编号",
                "aliases": ["doctor_id"],
                "semantic_type": "person_identifier",
                "physical_types": ["string"],
            },
        ],
    })


def feedback(
    feedback_id,
    *,
    project_id="project-a",
    snapshot_id="snapshot-a",
    field_id="field-a",
    field_name="LEGACY_PERSON_NO",
    ontology_version="0.1.0",
    concept_id="test.patient",
    decision="correct",
):
    """
    构造真实 Feedback 模型对象。

    不使用数据库，也不保存任何原始患者数据。
    """

    return Feedback(
        feedback_id=feedback_id,
        project_id=project_id,

        source_id="test-source",
        table_id="test-table",

        field_id=field_id,
        field_name=field_name,
        physical_type="string",

        ontology_id="test",
        ontology_version=ontology_version,

        snapshot_id=snapshot_id,

        reviewer_id="test-reviewer",

        reviewed_at=datetime(
            2026, 1, 1,
            tzinfo=timezone.utc,
        ),

        decision=decision,
        concept_id=concept_id,
    )


# ==========================================================
# 三、真实 Memory Matcher 测试
# ==========================================================

def test_reviewed_memory_reuse(snapshot):

    records = [
        feedback(
            "feedback-1",
            snapshot_id="snapshot-a",
        ),
        feedback(
            "feedback-2",
            snapshot_id="snapshot-b",
        ),
    ]

    matcher = MappingMemoryMatcher(
        records,
        "project-a",
        snapshot,
    )

    result = matcher.lookup(
        "legacy_person_no",
        "string",
    )

    assert result is not None
    assert result.concept_id == "test.patient"
    assert result.support == 2
    assert len(result.feedback_ids) == 2


def test_memory_project_isolation(snapshot):

    matcher = MappingMemoryMatcher(
        [
            feedback(
                "feedback-1",
                project_id="project-b",
            ),
        ],
        "project-a",
        snapshot,
    )

    # 其他项目的经验不得复用。
    assert matcher.lookup(
        "LEGACY_PERSON_NO",
        "string",
    ) is None


def test_memory_version_isolation(snapshot):

    matcher = MappingMemoryMatcher(
        [
            feedback(
                "feedback-1",
                ontology_version="0.0.9",
            ),
        ],
        "project-a",
        snapshot,
    )

    # 旧本体版本的经验不得直接复用。
    assert matcher.lookup(
        "LEGACY_PERSON_NO",
        "string",
    ) is None


def test_conflicting_memory_abstains(snapshot):

    records = [
        feedback(
            "feedback-1",
            snapshot_id="snapshot-a",
            concept_id="test.patient",
        ),
        feedback(
            "feedback-2",
            snapshot_id="snapshot-b",
            concept_id="test.doctor",
        ),
    ]

    matcher = MappingMemoryMatcher(
        records,
        "project-a",
        snapshot,
    )

    # 同一字段存在冲突的人工审核结果，
    # 不能将其中任何一个作为可靠历史经验。
    assert matcher.lookup(
        "LEGACY_PERSON_NO",
        "string",
    ) is None


def test_rejected_memory_is_not_reused(snapshot):

    matcher = MappingMemoryMatcher(
        [
            feedback(
                "feedback-1",
                decision="reject",
                concept_id=None,
            ),
        ],
        "project-a",
        snapshot,
    )

    assert matcher.lookup(
        "LEGACY_PERSON_NO",
        "string",
    ) is None


def test_exclude_current_snapshot(snapshot):

    records = [
        feedback(
            "feedback-1",
            snapshot_id="evaluation-snapshot",
        ),
    ]

    matcher = MappingMemoryMatcher(
        records,
        "project-a",
        snapshot,

        # 避免将评测集自身的审核答案作为历史经验。
        exclude_snapshot_id="evaluation-snapshot",
    )

    assert matcher.lookup(
        "LEGACY_PERSON_NO",
        "string",
    ) is None


def test_memory_physical_type_isolation(snapshot):

    matcher = MappingMemoryMatcher(
        [feedback("feedback-1")],
        "project-a",
        snapshot,
    )

    assert matcher.lookup(
        "LEGACY_PERSON_NO",
        "integer",
    ) is None
