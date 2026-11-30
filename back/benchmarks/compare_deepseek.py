
"""
ODGE V5 DeepSeek 真实模型评测。

评测目的：
1. 对比 V4 与 V5 的实际语义识别能力。
2. 验证 DeepSeek 对陌生字段的泛化能力。
3. 统计模型调用次数、Token 消耗和耗时。
4. 分析模型引入后是否增加错误映射。

安全边界：
- 只允许使用内置154字段合成验证集。
- 不读取真实医院数据。
- 不将评测答案发送给模型。
- 不向模型发送字段原始样本值。
- 必须显式指定 --live 才调用真实 API。
"""

import argparse
import json
import hashlib
import time

from pathlib import Path

from infrastructure.llm.deepseek import (
    DeepSeekProvider,
)

from benchmarks.validation_dataset import (
    build_validation_cases,
    dataset_summary,
)

from benchmarks.compare_versions import (
    evaluate,
)

from benchmarks.evaluation_metrics import (
    calculate_metrics,
    semantic_confusion_matrix,
    error_analysis,
)

from odge.profiling.profiler import (
    profile_fields,
)

from odge.semantic.classifier import (
    SemanticClassifier,
)

from odge.context.builder import build_graph

from odge.context.features import (
    context_features,
)

from odge.ontology.concepts import (
    OntologySnapshot,
)

from odge.ontology.alignment_v4 import (
    OntologyAlignerV4,
)

from odge.ontology.alignment_v5 import (
    OntologyAlignerV5,
)

from odge.semantic.semantic_document import (
    build_field_document,
)

from odge.semantic.llm_reasoner import (
    SemanticReasoner,
    PROMPT_VERSION,
)

from odge.sir.types import MappingStatus


BACK_DIR = Path(__file__).resolve().parents[1]


def summarize(report):
    """生成统一评测报告。"""

    rows = report["cases"]

    return {
        "metrics": calculate_metrics(rows),

        "semantic_confusion_matrix":
            semantic_confusion_matrix(rows),

        "error_analysis":
            error_analysis(rows),

        "cases": rows,
    }


def prepare_documents(
    cases,
    baseline_report,
):
    """
    为 V4 未映射字段构造模型输入。

    评测标签只用于最终指标计算，
    不参与模型输入和推理。
    """

    # 数据画像仍在本地执行。
    profile = profile_fields(
        [case[0] for case in cases],
        [[case[1] for case in cases]],
    )

    classifier = SemanticClassifier()

    first = {
        field.ordinal:
            classifier.recognize(field)

        for field in profile.fields
    }

    context = context_features(
        build_graph(profile),
        first,
    )

    documents = []

    for field, row in zip(
        profile.fields,
        baseline_report["cases"],
        strict=True,
    ):

        # 只根据 V4 输出状态选择待推理字段，
        # 不根据正确答案选择。
        if row["status"] != MappingStatus.UNMAPPED:
            continue

        semantic = classifier.recognize(
            field,
            context=context.get(field.ordinal),
        )

        documents.append(
            build_field_document(
                field,
                semantic,

                field_id=f"f{field.ordinal}",

                domain="medical",
            )
        )

    return documents


def main():

    parser = argparse.ArgumentParser(
        description="ODGE V5 DeepSeek benchmark"
    )

    parser.add_argument(
        "--live",
        action="store_true",
        help="Explicitly enable live API requests",
    )

    parser.add_argument(
        "--model",
        default=None,
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=16,
    )

    parser.add_argument(
        "--max-requests",
        type=int,
        default=30,
    )

    args = parser.parse_args()

    if not 1 <= args.batch_size <= 32:
        parser.error("Invalid batch size")

    # 加载固定版本的医疗本体。
    ontology_bytes = (
        BACK_DIR
        / "examples"
        / "medical-ontology.json"
    ).read_bytes()

    snapshot = (
        OntologySnapshot.model_validate_json(
            ontology_bytes
        )
    )

    cases = build_validation_cases()

    baseline = OntologyAlignerV4(snapshot)

    # 第一阶段：运行本地 V4 基线。
    started = time.perf_counter()

    v4 = evaluate(
        cases,
        baseline,
    )

    baseline_seconds = (
        time.perf_counter() - started
    )

    # 第二阶段：准备模型语义文档。
    documents = prepare_documents(
        cases,
        v4,
    )

    report = {
        "benchmark_version": "0.3.0",

        "prompt_version": PROMPT_VERSION,

        "synthetic": True,

        "dataset": dataset_summary(cases),

        "dataset_sha256": hashlib.sha256(
            json.dumps(
                cases,
                ensure_ascii=False,
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest(),

        "ontology": {
            "id": snapshot.ontology_id,
            "version": snapshot.version,

            "sha256": hashlib.sha256(
                ontology_bytes
            ).hexdigest(),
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
        },

        "variants": {
            "v4": summarize(v4),
        },

        "performance": {
            "v4_seconds": baseline_seconds,
        },
    }

    # 默认仅运行本地准备流程，不产生 API 费用。
    if not args.live:

        report["status"] = "dry_run"

        print(json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        ))

        return

    # 第三阶段：调用真实 DeepSeek API。
    started = time.perf_counter()

    with DeepSeekProvider(
        model=args.model,
        max_requests=args.max_requests,
    ) as provider:

        reasoner = SemanticReasoner(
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
            reasoner.validation_rejections
        )

    report["performance"][
        "llm_stage_seconds"
    ] = time.perf_counter() - started

    # 第四阶段：执行 V5 本体映射。
    # 网络推理结果已经准备完成，
    # 此处不再调用模型 API。
    aligner = OntologyAlignerV5(
        snapshot,
        predictions,
    )

    started = time.perf_counter()

    v5 = evaluate(
        cases,
        aligner,
    )

    report["performance"][
        "v5_local_seconds"
    ] = time.perf_counter() - started

    report["variants"]["v5_deepseek"] = (
        summarize(v5)
    )

    report["v5_statistics"] = (
        aligner.statistics
    )

    # 只保存模型结构化结果，
    # 不保存原始 HTTP 请求或 API Key。
    report["predictions"] = [
        prediction.model_dump(mode="json")
        for prediction in predictions.values()
    ]

    report["status"] = "completed"

    print(json.dumps(
        report,
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()
