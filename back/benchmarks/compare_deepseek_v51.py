
"""
ODGE V5.1 双通道真实模型评测。

评测内容：
1. 读取固定的154字段合成验证集。
2. 重新运行 V4 确定性基线。
3. 加载历史 V5 DeepSeek 评测结果。
4. 调用 V5.1 双通道模型推理。
5. 对比 V4、V5、V5.1 三个版本。
6. 记录模型消耗、拒识原因和决策轨迹。

安全原则：
只使用内置合成验证集。
默认不调用真实 API。
必须显式传入 --live。
"""

import argparse
import hashlib
import json
import time

from pathlib import Path

from infrastructure.llm.deepseek import (
    DeepSeekProvider,
)

from benchmarks.validation_dataset import (
    build_validation_cases,
    dataset_summary,
)

from benchmarks.compare_versions import evaluate

from benchmarks.compare_deepseek import (
    summarize,
    prepare_documents,
)

from odge.ontology.concepts import (
    OntologySnapshot,
)

from odge.ontology.alignment_v4 import (
    OntologyAlignerV4,
)

from odge.ontology.alignment_v51 import (
    OntologyAlignerV51,
)

from odge.semantic.dual_reasoner import (
    DualSemanticReasoner,
    PROMPT_VERSION,
)


BACK_DIR = Path(__file__).resolve().parents[1]


def fingerprint(value) -> str:
    """生成数据集指纹，防止错误比较不同测试集。"""

    content = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
    ).encode("utf-8")

    return hashlib.sha256(
        content
    ).hexdigest()


def compare_metrics(
    previous: dict,
    current: dict,
) -> dict:
    """计算两个算法版本的指标变化。"""

    keys = [
        "semantic_accuracy",
        "mapping_accuracy",
        "precision",
        "recall",
        "f1",
        "recall_at_5",
        "negative_false_mapping_rate",
        "coverage",
    ]

    comparison = {}

    for key in keys:

        before = previous.get(key)
        after = current.get(key)

        comparison[key] = {
            "before": before,
            "after": after,

            "delta": (
                after - before

                if before is not None
                and after is not None

                else None
            ),
        }

    return comparison


def main():

    parser = argparse.ArgumentParser(
        description="ODGE V5.1 dual semantic benchmark"
    )

    parser.add_argument(
        "--live",
        action="store_true",
    )

    parser.add_argument(
        "--model",
        default=None,
    )

    # 双通道输出比 V5 更长，
    # 因此默认每批12个字段。
    parser.add_argument(
        "--batch-size",
        type=int,
        default=12,
    )

    parser.add_argument(
        "--max-requests",
        type=int,
        default=40,
    )

    parser.add_argument(
        "--previous-report",
        type=Path,

        default=(
            BACK_DIR
            / "data"
            / "benchmarks"
            / "comparison_deepseek_v5.json"
        ),
    )

    args = parser.parse_args()

    if not 1 <= args.batch_size <= 32:
        parser.error("Invalid batch size")

    ontology_bytes = (
        BACK_DIR
        / "examples"
        / "medical-ontology.json"
    ).read_bytes()

    ontology_hash = hashlib.sha256(
        ontology_bytes
    ).hexdigest()

    snapshot = (
        OntologySnapshot.model_validate_json(
            ontology_bytes
        )
    )

    cases = build_validation_cases()

    dataset_hash = fingerprint(cases)

    # 读取历史 V5 真实评测结果。
    previous = json.loads(
        args.previous_report.read_text(
            encoding="utf-8"
        )
    )

    # 确保历史报告真实完成。
    if previous.get("status") != "completed":

        raise ValueError(
            "Previous benchmark is incomplete"
        )

    # 必须使用相同数据集才能进行横向比较。
    if (
        previous.get("dataset_sha256")
        != dataset_hash
    ):

        raise ValueError(
            "Benchmark dataset fingerprint mismatch"
        )

    # 本体版本和内容也必须一致。
    if (
        previous["ontology"]["sha256"]
        != ontology_hash
    ):

        raise ValueError(
            "Ontology fingerprint mismatch"
        )

    baseline = OntologyAlignerV4(snapshot)

    started = time.perf_counter()

    v4 = evaluate(
        cases,
        baseline,
    )

    baseline_seconds = (
        time.perf_counter() - started
    )

    documents = prepare_documents(
        cases,
        v4,
    )

    report = {
        "benchmark_version": "0.4.0",

        "algorithm_version": "0.5.1",

        "prompt_version": PROMPT_VERSION,

        "synthetic": True,

        "dataset": dataset_summary(cases),

        "dataset_sha256": dataset_hash,

        "ontology": {
            "id": snapshot.ontology_id,
            "version": snapshot.version,
            "sha256": ontology_hash,
        },

        "experiment": {
            "live_api": args.live,

            "batch_size": args.batch_size,

            "llm_fields": len(documents),

            "estimated_batches": (
                len(documents)
                + args.batch_size - 1
            ) // args.batch_size,

            "raw_sample_values_sent": False,

            "memory_enabled": False,
            "embedding_enabled": False,

            "dual_channel": True,

            # V5 使用历史报告，
            # 本轮不会重复调用旧版本模型。
            "v5_source": "historical_report",
        },

        "variants": {
            "v4": summarize(v4),

            "v5_deepseek":
                previous["variants"][
                    "v5_deepseek"
                ],
        },

        "historical_v5": {
            "model": previous.get("model"),

            "usage": previous.get("usage"),

            "performance":
                previous.get("performance"),
        },

        "performance": {
            "v4_seconds": baseline_seconds,
        },
    }

    # 默认只验证评测准备流程。
    if not args.live:

        report["status"] = "dry_run"

        print(json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        ))

        return

    # 优先沿用历史 V5 的模型标识，
    # 减少模型切换造成的实验变量。
    model = (
        args.model
        or previous.get("model")
    )

    started = time.perf_counter()

    with DeepSeekProvider(
        model=model,

        max_requests=args.max_requests,

        # 双通道输出更长，
        # 适当增加输出 Token 上限。
        max_tokens=8192,

    ) as provider:

        reasoner = DualSemanticReasoner(
            provider,
            snapshot,
            batch_size=args.batch_size,
        )

        predictions = reasoner.reason(
            documents
        )

        report["model"] = provider.model

        report["usage"] = (
            provider.usage_report()
        )

        report["validation_rejections"] = (
            dict(reasoner.rejections)
        )

    report["performance"][
        "llm_stage_seconds"
    ] = time.perf_counter() - started

    # 执行 V5.1 本地映射决策。
    aligner = OntologyAlignerV51(
        snapshot,
        predictions,
    )

    started = time.perf_counter()

    v51 = evaluate(
        cases,
        aligner,
    )

    report["performance"][
        "v51_local_seconds"
    ] = time.perf_counter() - started

    report["variants"][
        "v51_deepseek"
    ] = summarize(v51)

    report["v51_statistics"] = (
        dict(aligner.statistics)
    )

    report["decision_trace"] = (
        aligner.decision_trace
    )

    report["predictions"] = [
        item.model_dump(mode="json")
        for item in predictions.values()
    ]

    # 计算 V5.1 相对于 V5 的指标变化。
    report["comparison"] = compare_metrics(

        report["variants"][
            "v5_deepseek"
        ]["metrics"],

        report["variants"][
            "v51_deepseek"
        ]["metrics"],
    )

    report["status"] = "completed"

    print(json.dumps(
        report,
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()
