
"""
ODGE 模型语义推理根因分析工具。

模块目标：
1. 对比模型原始预测与最终 SIR 输出。
2. 区分模型语义错误和引擎决策错误。
3. 分析模型正确预测是否被引擎错误拒绝。
4. 为后续算法优化提供可量化依据。

本模块只读取已经生成的评测报告，
不会调用 DeepSeek API，也不会产生费用。
"""

import argparse
import json

from collections import Counter
from pathlib import Path


BACK_DIR = Path(__file__).resolve().parents[1]


def analyze(report: dict) -> dict:
    """
    分析模型预测与最终算法输出的差异。

    注意：
    当前分析器适用于 V5 评测协议。
    通过字段序号 f0、f1 等关联模型预测。
    """

    predictions = {
        item["field_id"]: item
        for item in report["predictions"]
    }

    rows = report["variants"][
        "v5_deepseek"
    ]["cases"]

    categories = Counter()

    errors = []

    for ordinal, row in enumerate(rows):

        expected = row["expected_semantic"]
        actual = row["semantic"]

        # 最终语义正确，不属于语义错误。
        if expected == actual:
            continue

        field_id = f"f{ordinal}"

        prediction = predictions.get(field_id)

        # 模型没有参与该字段推理。
        if prediction is None:

            category = "baseline_error"

        # 模型自身预测错误。
        elif (
            prediction["semantic_type"]
            != expected
        ):

            category = "model_semantic_error"

        # 模型预测正确，但由于共享不确定性
        # 导致语义分类结果被一并拒绝。
        elif (
            prediction["concept_id"] is None
            and prediction["uncertainty"] == "high"
        ):

            category = (
                "shared_uncertainty_rejection"
            )

        # 模型预测正确，但最终引擎输出错误。
        # 其他情况需要进一步分析约束和决策日志。
        else:

            category = "other_engine_rejection"

        categories[category] += 1

        errors.append({
            "field_id": field_id,
            "field_name": row["field"],

            "expected_semantic": expected,
            "actual_semantic": actual,

            "category": category,

            "model_prediction": prediction,
        })

    return {
        "analysis_version": "0.1.0",

        "model": report.get("model"),

        "total_fields": len(rows),

        "semantic_error_count": len(errors),

        "error_categories": dict(categories),

        "errors": errors,
    }


def main():

    parser = argparse.ArgumentParser(
        description="ODGE DeepSeek root cause analysis"
    )

    parser.add_argument(
        "--report",
        type=Path,

        default=(
            BACK_DIR
            / "data"
            / "benchmarks"
            / "comparison_deepseek_v5.json"
        ),
    )

    args = parser.parse_args()

    report = json.loads(
        args.report.read_text(
            encoding="utf-8"
        )
    )

    result = analyze(report)

    print(json.dumps(
        result,
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()
