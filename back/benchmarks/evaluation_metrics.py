
"""
ODGE-Bench 通用评测指标。

将算法执行与指标计算分离。

支持：
- 语义识别准确率
- 本体映射 Precision / Recall / F1
- 候选 Recall@5
- 错误映射率
- 映射覆盖率
- 主动拒识率
- 选择性风险
- 语义类型混淆矩阵
- 评分分桶统计

注意：
评分分桶用于观察评分与正确率的关系，
并不代表已经完成概率校准。
"""

from collections import Counter, defaultdict


def safe_div(numerator, denominator):
    """分母为零时返回 None，表示指标未定义。"""

    if denominator == 0:
        return None

    return numerator / denominator


def calculate_metrics(rows):
    """
    根据逐字段评测结果计算整体指标。

    rows 使用现有 compare_versions.evaluate
    返回的 cases 格式。
    """

    total = len(rows)

    # 正样本：存在明确目标本体概念。
    positives = [
        row for row in rows
        if row["expected_concept"] is not None
    ]

    # 负样本：不应该映射到当前本体。
    negatives = [
        row for row in rows
        if row["expected_concept"] is None
    ]

    # 所有产生映射建议的字段。
    proposed = [
        row for row in rows
        if row["concept"] is not None
    ]

    # 正确映射数量。
    tp = sum(
        row["concept"] == row["expected_concept"]
        for row in positives
    )

    # 错误映射数量。
    # 包括正样本映射到错误概念，
    # 以及负样本被错误映射。
    fp = len(proposed) - tp

    # 未正确完成映射的正样本数量。
    fn = len(positives) - tp

    # 正确拒识的负样本数量。
    tn = sum(
        row["concept"] is None
        for row in negatives
    )

    precision = safe_div(tp, tp + fp)
    recall = safe_div(tp, tp + fn)

    # 使用计数形式计算 F1，避免中间除零。
    f1 = safe_div(
        2 * tp,
        2 * tp + fp + fn,
    )

    # 候选召回：只统计满足本体硬约束的候选。
    recalled = sum(
        any(
            candidate["concept_id"]
            == row["expected_concept"]
            and not candidate["violations"]
            for candidate in row["candidates"][:5]
        )
        for row in positives
    )

    semantic_correct = sum(
        row["semantic"]
        == row["expected_semantic"]
        for row in rows
    )

    negative_false = sum(
        row["concept"] is not None
        for row in negatives
    )

    status_counts = Counter(
        row["status"]
        for row in rows
    )

    return {
        "total_fields": total,
        "positive_fields": len(positives),
        "negative_fields": len(negatives),

        # 映射任务计数。
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,

        # 语义识别指标。
        "semantic_accuracy": safe_div(
            semantic_correct, total
        ),

        # 本体映射指标。
        "mapping_accuracy": recall,
        "precision": precision,
        "recall": recall,
        "f1": f1,

        "recall_at_5": safe_div(
            recalled, len(positives)
        ),

        # 负样本风险。
        "negative_false_mapping_rate": safe_div(
            negative_false,
            len(negatives),
        ),

        # 系统映射覆盖率。
        "coverage": safe_div(
            len(proposed), total
        ),

        # 未产生映射建议的比例。
        "abstention_rate": safe_div(
            total - len(proposed), total
        ),

        # 已产生建议中的错误比例。
        "selective_risk": safe_div(
            fp, len(proposed)
        ),

        "status_distribution": dict(
            status_counts
        ),
    }


def semantic_confusion_matrix(rows):
    """
    生成语义识别混淆矩阵。

    外层键：预期语义类型。
    内层键：实际识别语义类型。
    值：出现次数。

    可供后续前端热力图直接使用。
    """

    matrix = defaultdict(Counter)

    for row in rows:
        matrix[
            row["expected_semantic"]
        ][row["semantic"]] += 1

    return {
        expected: dict(actual)
        for expected, actual
        in sorted(matrix.items())
    }


def score_distribution(rows):
    """
    对已经产生映射建议的字段进行评分分桶。

    用于观察：
    - 高分建议是否真的具有更高正确率。
    - 是否存在高分错误映射。
    - 是否需要调整决策阈值。

    不将启发式评分直接视为正确概率。
    """

    buckets = [
        {
            "range": "0.00-0.60",
            "min": 0.00,
            "max": 0.60,
        },
        {
            "range": "0.60-0.80",
            "min": 0.60,
            "max": 0.80,
        },
        {
            "range": "0.80-0.95",
            "min": 0.80,
            "max": 0.95,
        },
        {
            "range": "0.95-1.00",
            "min": 0.95,
            "max": 1.00,
        },
    ]

    for bucket in buckets:
        bucket["count"] = 0
        bucket["correct"] = 0
        bucket["incorrect"] = 0

    for row in rows:

        if row["concept"] is None:
            continue

        # 只读取实际被选中的候选评分，
        # 不直接假设列表第一项就是最终候选。
        selected = next(
            (
                candidate
                for candidate in row["candidates"]
                if candidate["concept_id"]
                == row["concept"]
            ),
            None,
        )

        if selected is None:
            continue

        score = selected["score"]

        for bucket in buckets:

            matched = (
                bucket["min"] <= score
                < bucket["max"]
            ) or (
                score == 1.0
                and bucket["max"] == 1.0
            )

            if not matched:
                continue

            bucket["count"] += 1

            if (
                row["concept"]
                == row["expected_concept"]
            ):
                bucket["correct"] += 1
            else:
                bucket["incorrect"] += 1

            break

    for bucket in buckets:
        bucket["empirical_accuracy"] = safe_div(
            bucket["correct"],
            bucket["count"],
        )

    return buckets


def error_analysis(rows):
    """将错误划分为可定位的算法问题。"""

    errors = {
        "semantic_errors": [],
        "retrieval_misses": [],
        "decision_misses": [],
        "wrong_mappings": [],
        "negative_false_mappings": [],
    }

    for row in rows:

        name = row["field"]
        expected = row["expected_concept"]
        actual = row["concept"]

        if (
            row["semantic"]
            != row["expected_semantic"]
        ):
            errors["semantic_errors"].append(name)

        # 负样本被错误映射。
        if expected is None:

            if actual is not None:
                errors[
                    "negative_false_mappings"
                ].append(name)

            continue

        # 正样本已经正确映射。
        if actual == expected:
            continue

        if actual is not None:
            errors["wrong_mappings"].append(name)

        # 判断正确概念是否进入候选集合。
        recalled = any(
            candidate["concept_id"] == expected
            and not candidate["violations"]
            for candidate in row["candidates"]
        )

        if recalled:
            errors["decision_misses"].append(name)
        else:
            errors["retrieval_misses"].append(name)

    return {
        key: {
            "count": len(values),
            "fields": values,
        }
        for key, values in errors.items()
    }
