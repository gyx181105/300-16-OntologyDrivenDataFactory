
"""
ODGE 多版本算法验证运行器。

主要职责：
1. 加载固定版本的医疗本体。
2. 加载154字段合成验证集。
3. 对 V1、V2、V3、V4 进行同集评测。
4. 进行多轮性能计时。
5. 输出统一 JSON 评测报告。

默认不注入历史标签，不调用 Embedding，
用于比较算法的基础泛化能力。

可通过 --embedding 参数启用真实本地向量服务。
"""

import argparse
import hashlib
import json
import platform
import statistics
import time

from pathlib import Path

from benchmarks.compare_versions import evaluate

from benchmarks.validation_dataset import (
    build_validation_cases,
    dataset_summary,
)

from benchmarks.evaluation_metrics import (
    calculate_metrics,
    semantic_confusion_matrix,
    score_distribution,
    error_analysis,
)

from odge.ontology.concepts import OntologySnapshot
from odge.ontology.alignment import OntologyAligner
from odge.ontology.alignment_v2 import OntologyAlignerV2
from odge.ontology.alignment_v3 import OntologyAlignerV3
from odge.ontology.alignment_v4 import OntologyAlignerV4

from odge.matching.retriever import ConceptRetriever
from odge.matching.embedding_index import EmbeddingIndex

from app.core.config import EmbeddingConfig


BACK_DIR = Path(__file__).resolve().parents[1]


def fingerprint(value):
    """生成评测数据指纹，便于复现实验。"""

    payload = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
    ).encode("utf-8")

    return hashlib.sha256(payload).hexdigest()


def run_variant(
    cases,
    aligner,
    *,
    repeats=5,
    warmups=1,
):
    """
    执行一个算法版本的多轮评测。

    warmups:
        正式计时前的预热次数。

    repeats:
        正式评测次数。

    注意：
    此处计时包含数据画像、上下文构建、
    语义识别和本体映射，不包含数据库写入。
    """

    # 预热，降低首次初始化对计时的影响。
    for _ in range(warmups):
        evaluate(cases, aligner)

    durations = []
    report = None
    first_rows = None
    deterministic = True

    for _ in range(repeats):

        started = time.perf_counter()

        report = evaluate(
            cases,
            aligner,
        )

        durations.append(
            time.perf_counter() - started
        )

        rows = report["cases"]

        # 检查多轮输出是否完全一致。
        if first_rows is None:
            first_rows = rows
        elif rows != first_rows:
            deterministic = False

    rows = report["cases"]

    median_seconds = statistics.median(
        durations
    )

    return {
        "metrics": calculate_metrics(rows),

        "performance": {
            "repeats": repeats,
            "warmups": warmups,

            "min_seconds": min(durations),
            "max_seconds": max(durations),

            "mean_seconds": statistics.mean(
                durations
            ),

            "median_seconds": median_seconds,

            "fields_per_second": (
                len(cases) / median_seconds
                if median_seconds > 0
                else None
            ),

            "samples_seconds": durations,

            "deterministic_output": deterministic,
        },

        "semantic_confusion_matrix":
            semantic_confusion_matrix(rows),

        "score_distribution":
            score_distribution(rows),

        "error_analysis":
            error_analysis(rows),

        "cases": rows,
    }


def main():

    parser = argparse.ArgumentParser(
        description="ODGE validation benchmark"
    )

    parser.add_argument(
        "--repeats",
        type=int,
        default=5,
    )

    parser.add_argument(
        "--warmups",
        type=int,
        default=1,
    )

    parser.add_argument(
        "--embedding",
        action="store_true",
    )

    parser.add_argument(
        "--embedding-url",
        default="http://127.0.0.1:8081/v1",
    )

    parser.add_argument(
        "--embedding-model",
        default="BAAI/bge-small-zh-v1.5",
    )

    parser.add_argument(
        "--dimension",
        type=int,
        default=512,
    )

    args = parser.parse_args()

    # 限制评测参数，防止误操作导致长时间运行。
    if not 1 <= args.repeats <= 100:
        parser.error(
            "--repeats must be between 1 and 100"
        )

    if not 0 <= args.warmups <= 10:
        parser.error(
            "--warmups must be between 0 and 10"
        )

    # 加载固定本体快照。
    ontology_path = (
        BACK_DIR
        / "examples"
        / "medical-ontology.json"
    )

    ontology_bytes = ontology_path.read_bytes()

    snapshot = OntologySnapshot.model_validate_json(
        ontology_bytes
    )

    cases = build_validation_cases()

    # 不允许在基础验证集中注入答案式历史记忆。
    variants = {
        "v1": OntologyAligner(
            ConceptRetriever(snapshot)
        ),

        "v2": OntologyAlignerV2(snapshot),

        "v3_empty": OntologyAlignerV3(snapshot),

        "v4_empty": OntologyAlignerV4(snapshot),
    }

    report = {
        "benchmark_version": "0.2.0",

        "dataset": dataset_summary(cases),

        "dataset_sha256": fingerprint(cases),

        "ontology": {
            "id": snapshot.ontology_id,
            "version": snapshot.version,
            "concept_count": len(snapshot.concepts),

            "sha256": hashlib.sha256(
                ontology_bytes
            ).hexdigest(),
        },

        "environment": {
            "python": platform.python_version(),
            "system": platform.system(),
            "machine": platform.machine(),
        },

        "experiment": {
            "synthetic": True,
            "memory_enabled": False,
            "embedding_requested": args.embedding,
            "repeats": args.repeats,
            "warmups": args.warmups,
        },

        "variants": {},
    }

    # 可选的真实 Embedding 实验。
    if args.embedding:

        config = EmbeddingConfig(
            enabled=True,
            base_url=args.embedding_url,
            model=args.embedding_model,
            dimension=args.dimension,
        )

        index = EmbeddingIndex(
            snapshot,
            config,
            BACK_DIR
            / "data"
            / "indexes"
            / "embedding",
        )

        started = time.perf_counter()

        # 构建或加载本体向量索引。
        index.build()

        report["embedding"] = {
            "model": args.embedding_model,
            "dimension": args.dimension,
            "index_prepare_seconds": (
                time.perf_counter() - started
            ),
        }

        variants["v4_embedding"] = (
            OntologyAlignerV4(
                snapshot,
                embedding_index=index,
            )
        )

    # 逐版本执行评测。
    for name, aligner in variants.items():

        report["variants"][name] = run_variant(
            cases,
            aligner,
            repeats=args.repeats,
            warmups=args.warmups,
        )

    # 统一输出 JSON，便于命令行重定向保存。
    print(json.dumps(
        report,
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()
