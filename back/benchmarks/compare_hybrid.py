
"""Compare deterministic and hybrid alignment.

Synthetic development experiments only.
"""

import argparse
import json
import time
from pathlib import Path

from benchmarks.compare_versions import (
    CASES,
    EXTRA,
    evaluate,
)

from odge.ontology.concepts import OntologySnapshot
from odge.ontology.alignment import OntologyAligner
from odge.ontology.alignment_v2 import OntologyAlignerV2
from odge.ontology.alignment_v3 import OntologyAlignerV3

from odge.matching.retriever import ConceptRetriever
from odge.matching.memory_matcher import (
    MappingMemoryMatcher,
    MemoryEvidence,
)
from odge.matching.embedding_index import EmbeddingIndex
from odge.matching.hybrid_fusion import HybridFusionEngine

from app.core.config import EmbeddingConfig


BACK_DIR = Path(__file__).resolve().parents[1]


class SyntheticMemory:

    """Explicit simulated prior knowledge.

    Not evidence of real cross-dataset generalization.
    """

    def __init__(self, snapshot):

        self.ontology_id = snapshot.ontology_id
        self.ontology_version = snapshot.version

        self.entries = {
            "ry_rq": "medical.admission",
        }

    def lookup(
        self,
        field_name,
        physical_type,
    ):

        concept_id = self.entries.get(
            field_name.strip().casefold()
        )

        if concept_id is None:
            return None

        return MemoryEvidence(
            concept_id=concept_id,
            score=0.85,
            support=3,
            feedback_ids=(
                "synthetic-review-1",
                "synthetic-review-2",
                "synthetic-review-3",
            ),
        )


def run_variant(cases, aligner):

    started = time.perf_counter()

    report = evaluate(cases, aligner)

    report["elapsed_seconds"] = (
        time.perf_counter() - started
    )

    return report


def check_fusion():

    engine = HybridFusionEngine()

    base = engine.fuse(
        base_score=0.3125,
        semantic_score=0.85,
    )

    enhanced = engine.fuse(
        base_score=0.3125,
        semantic_score=0.85,
        memory_score=0.85,
    )

    blocked = engine.fuse(
        base_score=0.95,
        memory_score=0.98,
        embedding_score=0.99,
        violations=["physical_type_incompatible"],
    )

    embedding_only = engine.fuse(
        base_score=0.1,
        embedding_score=1.0,
    )

    assert not base.eligible
    assert enhanced.eligible
    assert blocked.score == 0
    assert not blocked.eligible
    assert not embedding_only.eligible

    return {
        "base_score": base.score,
        "memory_enhanced_score": enhanced.score,
        "constraint_blocked_score": blocked.score,
        "embedding_only_eligible": embedding_only.eligible,
        "passed": True,
    }


def main():

    parser = argparse.ArgumentParser()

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

    snapshot = OntologySnapshot.model_validate_json(
        (
            BACK_DIR
            / "examples"
            / "medical-ontology.json"
        ).read_bytes()
    )

    cases = CASES + EXTRA

    empty_memory = MappingMemoryMatcher(
        [],
        "benchmark-project",
        snapshot,
    )

    assert len(empty_memory) == 0

    memory = SyntheticMemory(snapshot)

    report = {
        "synthetic": True,
        "split": "development",
        "memory_mode": "simulated_prior_reviews",
        "case_count": len(cases),
        "fusion_checks": check_fusion(),
        "variants": {},
    }

    report["variants"]["v1"] = run_variant(
        cases,
        OntologyAligner(
            ConceptRetriever(snapshot)
        ),
    )

    report["variants"]["v2"] = run_variant(
        cases,
        OntologyAlignerV2(snapshot),
    )

    report["variants"]["v3_empty"] = run_variant(
        cases,
        OntologyAlignerV3(
            snapshot,
            memory=empty_memory,
        ),
    )

    report["variants"]["v3_memory"] = run_variant(
        cases,
        OntologyAlignerV3(
            snapshot,
            memory=memory,
        ),
    )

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

        index.build()

        report["embedding_index_seconds"] = (
            time.perf_counter() - started
        )

        report["variants"]["v3_hybrid"] = run_variant(
            cases,
            OntologyAlignerV3(
                snapshot,
                memory=memory,
                embedding_index=index,
            ),
        )

    print(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
