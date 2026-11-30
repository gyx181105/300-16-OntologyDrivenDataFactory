
"""Adaptive hybrid ontology alignment."""

import httpx

from odge.matching.hybrid_fusion import (
    FusionConfig,
    HybridFusionEngine,
)
from odge.matching.field_normalizer import token_key
from odge.matching.scoring import score_concept
from odge.ontology.constraints import violations

from odge.semantic.models import SemanticCandidate
from odge.semantic.type_system import SemanticType

from odge.sir.models import ConceptCandidate
from odge.sir.types import MappingStatus
from odge.sir.validator import validate_sir

from .alignment_v2 import OntologyAlignerV2


class OntologyAlignerV3:

    def __init__(
        self,
        snapshot,
        *,
        memory=None,
        embedding_index=None,
        fusion_config=None,
        top_k=5,
    ):

        if top_k < 1:
            raise ValueError("Invalid top_k")

        self.snapshot = snapshot
        self.memory = memory
        self.embedding_index = embedding_index
        self.top_k = top_k

        self.config = (
            fusion_config or FusionConfig()
        )

        self.fusion = HybridFusionEngine(
            self.config
        )

        self.baseline = OntologyAlignerV2(
            snapshot,
            threshold=self.config.threshold,
            margin=self.config.margin,
            top_k=top_k,
        )

        self.concepts = {
            c.concept_id: c
            for c in snapshot.concepts
        }

        if memory is not None:
            if (
                memory.ontology_id,
                memory.ontology_version,
            ) != (
                snapshot.ontology_id,
                snapshot.version,
            ):
                raise ValueError(
                    "Memory ontology mismatch"
                )

        if embedding_index is not None:
            if embedding_index.snapshot != snapshot:
                raise ValueError(
                    "Embedding ontology mismatch"
                )

    def _rank(
        self,
        field,
        semantic,
        baseline,
        memory,
        embedding_scores,
    ):

        original = {
            c.concept_id: c
            for c in baseline.concept_candidates
        }

        ids = set(original)
        ids.update(embedding_scores)

        if memory is not None:
            ids.add(memory.concept_id)

        ranked = []

        for concept_id in sorted(ids):

            concept = self.concepts.get(concept_id)

            if concept is None:
                continue

            base = original.get(concept_id)

            if base is None:
                base = score_concept(
                    field,
                    semantic,
                    concept,
                )

            errors = violations(
                field,
                semantic,
                concept,
            )

            key = token_key(field.name)

            token_score = float(
                bool(key)
                and any(
                    token_key(alias) == key
                    for alias in (
                        concept.label,
                        *concept.aliases,
                    )
                )
            )

            lexical = max(
                base.evidence.get("lexical", 0.0),
                token_score,
            )

            semantic_score = max(
                (
                    c.score
                    for c in semantic.candidates
                    if c.kind == concept.semantic_type
                ),
                default=0.0,
            )

            physical = float(
                not concept.physical_types
                or field.inferred_type
                in concept.physical_types
            )

            base_score = max(
                base.score,
                0.65 * lexical
                + 0.25 * semantic_score
                + 0.10 * physical,
            )

            memory_score = 0.0
            memory_support = 0

            if (
                memory is not None
                and memory.concept_id == concept_id
            ):
                memory_score = memory.score
                memory_support = memory.support

            fused = self.fusion.fuse(
                base_score=base_score,
                lexical_score=lexical,
                semantic_score=semantic_score,
                memory_score=memory_score,
                embedding_score=embedding_scores.get(
                    concept_id,
                    0.0,
                ),
                violations=errors,
            )

            ranked.append(
                ConceptCandidate(
                    concept_id=concept_id,
                    score=fused.score,
                    evidence={
                        **base.evidence,
                        **fused.evidence,
                        "token_alias": token_score,
                        "physical": physical,
                        "memory_support": float(
                            memory_support
                        ),
                    },
                    violations=errors,
                )
            )

        ranked.sort(
            key=lambda c: (
                -c.score,
                c.concept_id,
            )
        )

        return ranked

    def _decide(self, ranked):

        compatible = [
            c for c in ranked
            if not c.violations
        ]

        if not compatible:
            return MappingStatus.UNMAPPED, None

        first = compatible[0]

        if not first.evidence.get(
            "decision_eligible",
            0,
        ):
            return MappingStatus.UNMAPPED, None

        if len(compatible) > 1:

            gap = (
                first.score
                - compatible[1].score
            )

            if gap < self.config.margin:
                return MappingStatus.AMBIGUOUS, None

        return (
            MappingStatus.PROPOSED,
            first.concept_id,
        )

    def align(
        self,
        field,
        semantic,
        **scope,
    ):

        baseline = self.baseline.align(
            field,
            semantic,
            **scope,
        )

        # Preserve V2's ontology-backed semantics.
        if (
            semantic.kind == SemanticType.UNKNOWN
            and baseline.semantic_type
            != SemanticType.UNKNOWN
        ):
            semantic = semantic.model_copy(
                update={
                    "kind": baseline.semantic_type,
                    "candidates": [
                        SemanticCandidate(
                            kind=baseline.semantic_type,
                            score=0.85,
                            evidence={
                                "ontology_alias": 1.0
                            },
                        )
                    ] + [
                        c for c in semantic.candidates
                        if c.kind != baseline.semantic_type
                    ],
                }
            )

        memory = None

        if self.memory is not None:
            memory = self.memory.lookup(
                field.name,
                field.inferred_type,
            )

        memory_conflict = (
            memory is not None
            and baseline.proposed_concept_id is not None
            and memory.concept_id
            != baseline.proposed_concept_id
        )

        # Back-inference from reviewed memory.
        if (
            memory is not None
            and semantic.kind == SemanticType.UNKNOWN
        ):

            concept = self.concepts.get(
                memory.concept_id
            )

            if (
                concept is not None
                and not violations(
                    field,
                    semantic,
                    concept,
                )
            ):

                semantic = semantic.model_copy(
                    update={
                        "kind": concept.semantic_type,
                        "candidates": [
                            SemanticCandidate(
                                kind=concept.semantic_type,
                                score=memory.score,
                                evidence={
                                    "reviewed_memory": 1.0
                                },
                            )
                        ] + [
                            c for c in semantic.candidates
                            if c.kind != concept.semantic_type
                        ],
                    }
                )

        ranked = self._rank(
            field,
            semantic,
            baseline,
            memory,
            {},
        )

        status, selected = self._decide(ranked)

        if memory_conflict:
            status = MappingStatus.AMBIGUOUS
            selected = None

        embedding_failed = False

        # Invoke embeddings only when cheaper evidence
        # cannot resolve the mapping.
        if (
            status != MappingStatus.PROPOSED
            and not memory_conflict
            and self.embedding_index is not None
        ):

            try:
                candidates = self.embedding_index.search(
                    field.name,
                    physical_type=field.inferred_type,
                    top_k=self.top_k,
                )

                embedding_scores = {
                    c["concept_id"]: c["score"]
                    for c in candidates
                }

                ranked = self._rank(
                    field,
                    semantic,
                    baseline,
                    memory,
                    embedding_scores,
                )

                status, selected = self._decide(
                    ranked
                )

            except (
                httpx.HTTPError,
                ValueError,
                RuntimeError,
                KeyError,
                TypeError,
                OSError,
            ):
                embedding_failed = True

        if embedding_failed:
            ranked = [
                c.model_copy(
                    update={
                        "evidence": {
                            **c.evidence,
                            "embedding_failed": 1.0,
                        }
                    }
                )
                for c in ranked
            ]

        provenance = baseline.provenance.model_copy(
            update={
                "algorithm_version": "alignment-0.3.0"
            }
        )

        result = baseline.model_copy(
            update={
                "semantic_type": semantic.kind,
                "concept_candidates": ranked[:self.top_k],
                "proposed_concept_id": selected,
                "status": status,
                "review_required": True,
                "provenance": provenance,
            }
        )

        validate_sir(
            result,
            self.snapshot,
        )

        return result
