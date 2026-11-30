
"""
ODGE V5.2 上下文消融评测。

实验组：
A: V5.1 原始字段推理。
B: V5.2 Prompt，无额外上下文。
C: 增加数据画像。
D: 增加表结构。
E: 增加 FCG 邻域。

所有实验使用相同合成数据、本体、
目标字段、模型和本地决策策略。

默认 Dry Run，不产生 API 费用。
"""

import argparse
import json
import time

from collections import Counter
from pathlib import Path

from infrastructure.llm.deepseek import (
    DeepSeekProvider,
)

from benchmarks.context_dataset import (
    build_context_tables,
)

from benchmarks.evaluation_metrics import (
    calculate_metrics,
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

from odge.semantic.semantic_document import (
    FieldSemanticDocument,
)

from odge.semantic.context_document import (
    build_context_documents,
    ProfileEvidence,
    TableEvidence,
)

from odge.semantic.dual_reasoner import (
    DualSemanticReasoner,
)

from odge.semantic.context_reasoner import (
    ContextSemanticReasoner,
)

from odge.ontology.concepts import (
    OntologySnapshot,
)

from odge.ontology.alignment_v51 import (
    OntologyAlignerV51,
)

from odge.ontology.alignment_v52 import (
    OntologyAlignerV52,
)


BACK_DIR = Path(__file__).resolve().parents[1]


VARIANTS = (
    "v51_field_only",
    "v52_prompt_only",
    "v52_profile",
    "v52_table",
    "v52_full",
)


def ablate(document, variant):
    """
    控制上下文变量。

    不修改原始语义文档，
    每个实验组生成独立副本。
    """

    if variant == "v51_field_only":

        # 只保留旧版协议允许的字段。
        return FieldSemanticDocument(
            field_id=document.field_id,

            field_name=document.field_name,

            tokens=document.tokens,

            physical_type=document.physical_type,

            initial_semantic=(
                document.initial_semantic
            ),

            domain=document.domain,
        )

    changes = {}

    if variant == "v52_prompt_only":

        changes["profile"] = ProfileEvidence(
            available=False,

            sample_size_bucket="withheld",
        )

    if variant in {
        "v52_prompt_only",
        "v52_profile",
    }:

        changes["table"] = TableEvidence(
            table_name="",

            field_count=0,

            nearby_fields=[],
        )

    if variant != "v52_full":

        changes["neighbors"] = []

    return document.model_copy(
        update=changes
    )


def prepare_table(table):
    """
    在本地生成画像和上下文。

    评测标签不参与画像和语义文档构建。
    """

    profile = profile_fields(
        list(table.fields),

        [
            list(row)
            for row in table.rows
        ],
    )

    documents = build_context_documents(
        profile,

        table_name=table.name,

        domain="medical",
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

    semantics = {
        field.ordinal:
            classifier.recognize(
                field,

                context=context.get(
                    field.ordinal
                ),
            )

        for field in profile.fields
    }

    return profile, documents, semantics


def evaluate_variant(
    provider,
    snapshot,
    prepared,
    variant,
    *,
    batch_size,
):
    """执行一个完整的消融实验组。"""

    rows = []

    statistics = Counter()

    rejections = Counter()

    request_sizes = []

    started = time.perf_counter()

    for table, profile, documents, semantics in (
        prepared
    ):

        # 每张表独立执行。
        # 避免不同表的 f0、f1 字段 ID 冲突。
        target_ids = {
            f"f{target.ordinal}"

            for target in table.targets
        }

        selected = [
            ablate(doc, variant)

            for doc in documents

            if doc.field_id in target_ids
        ]

        if variant == "v51_field_only":

            reasoner = DualSemanticReasoner(
                provider,

                snapshot,

                batch_size=batch_size,
            )

        else:

            reasoner = ContextSemanticReasoner(
                provider,

                snapshot,

                batch_size=batch_size,
            )

        predictions = reasoner.reason(
            selected
        )

        rejections.update(
            reasoner.rejections
        )

        if variant == "v51_field_only":

            aligner = OntologyAlignerV51(
                snapshot,

                predictions,
            )

        else:

            aligner = OntologyAlignerV52(
                snapshot,

                predictions,

                documents=selected,
            )

            request_sizes.extend(
                reasoner.context_provider
                .request_sizes
            )

        field_index = {
            field.ordinal: field

            for field in profile.fields
        }

        # 人工标签仅在最终评价阶段使用。
        for target in table.targets:

            ordinal = target.ordinal

            field = field_index[ordinal]

            sir = aligner.align(
                field,

                semantics[ordinal],

                field_id=f"f{ordinal}",

                source_id="synthetic-context",

                table_id=table.name,

                snapshot_id=table.name,

                profile_ref=(
                    f"{table.name}:{ordinal}"
                ),
            )

            rows.append({

                "table": table.name,

                "field": field.name,

                "expected_semantic":
                    target.semantic,

                "semantic":
                    str(sir.semantic_type),

                "expected_concept":
                    target.concept_id,

                "concept":
                    sir.proposed_concept_id,

                "status":
                    str(sir.status),

                "candidates": [
                    item.model_dump(mode="json")

                    for item in sir.concept_candidates
                ],

                "decision_trace":
                    aligner.decision_trace[
                        f"f{ordinal}"
                    ],
            })

        statistics.update(
            aligner.statistics
        )

    return {
        "metrics": calculate_metrics(rows),

        "error_analysis": error_analysis(rows),

        "statistics": dict(statistics),

        "validation_rejections": dict(
            rejections
        ),

        "performance": {
            "elapsed_seconds": (
                time.perf_counter() - started
            ),

            "request_input_bytes":
                request_sizes,
        },

        "cases": rows,
    }


def main():

    parser = argparse.ArgumentParser(
        description="ODGE context ablation benchmark"
    )

    parser.add_argument(
        "--live",
        action="store_true",
    )

    parser.add_argument(
        "--model",
        default="deepseek-chat",
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=8,
    )

    parser.add_argument(
        "--max-requests",
        type=int,
        default=60,
    )

    parser.add_argument(
        "--variants",
        nargs="+",
        choices=VARIANTS,
        default=list(VARIANTS),
    )

    args = parser.parse_args()

    if not 1 <= args.batch_size <= 32:
        parser.error("Invalid batch size")

    if len(set(args.variants)) != len(
        args.variants
    ):
        parser.error("Duplicate variants")

    snapshot = (
        OntologySnapshot.model_validate_json(
            (
                BACK_DIR
                / "examples"
                / "medical-ontology.json"
            ).read_bytes()
        )
    )

    tables = build_context_tables()

    prepared = [
        (
            table,
            *prepare_table(table),
        )

        for table in tables
    ]

    target_count = sum(
        len(table.targets)

        for table in tables
    )

    batches_per_variant = sum(
        (
            len(table.targets)
            + args.batch_size - 1
        ) // args.batch_size

        for table in tables
    )

    report = {

        "benchmark_version":
            "context-benchmark-0.1.0",

        "synthetic": True,

        "model": args.model,

        "experiment": {
            "live_api": args.live,

            "table_count": len(tables),

            "target_fields": target_count,

            "variants": args.variants,

            "batch_size": args.batch_size,

            "estimated_requests": (
                batches_per_variant
                * len(args.variants)
            ),

            "raw_sample_values_sent": False,

            "memory_enabled": False,

            "embedding_enabled": False,
        },

        "variants": {},
    }

    if not args.live:

        report["status"] = "dry_run"

        print(json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        ))

        return

    if (
        report["experiment"][
            "estimated_requests"
        ] > args.max_requests
    ):

        parser.error(
            "Estimated requests exceed budget"
        )

    with DeepSeekProvider(
        model=args.model,

        max_requests=args.max_requests,

        max_tokens=8192,

    ) as provider:

        for variant in args.variants:

            before = provider.usage_report()

            result = evaluate_variant(
                provider,

                snapshot,

                prepared,

                variant,

                batch_size=args.batch_size,
            )

            after = provider.usage_report()

            # 按实验组记录增量消耗。
            result["usage"] = {

                key: value - before.get(key, 0)

                for key, value in after.items()

                if isinstance(value, (int, float))
            }

            report["variants"][variant] = (
                result
            )

        report["usage"] = (
            provider.usage_report()
        )

    report["status"] = "completed"

    print(json.dumps(
        report,
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()
