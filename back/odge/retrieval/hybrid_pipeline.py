"""
ODGE 2.0 混合语义检索流水线。

Concept Document
    -> BGE-M3
    -> Qdrant Index

Field Semantic Document
    -> BGE-M3
    -> Hybrid Retrieval
    -> BGE Reranker
    -> Ranked Candidates

本模块只负责候选召回与精排，
不直接决定最终本体映射。
"""

from pydantic import BaseModel, Field

from infrastructure.model_gateway.gateway import (
    ModelGateway,
)

from infrastructure.model_gateway.contracts import (
    RerankCandidate,
)

from infrastructure.vectorstore.qdrant_hybrid import (
    ConceptVectorRecord,
    IndexScope,
    QdrantHybridStore,
)


class ConceptDocument(BaseModel):
    """统一概念文档。"""

    concept_id: str = Field(min_length=1)

    document: str = Field(min_length=1)


class RankedConcept(BaseModel):
    """多阶段检索结果。"""

    concept_id: str

    document: str

    retrieval_score: float

    retrieval_rank: int

    reranker_score: float

    final_rank: int


class HybridRetrievalPipeline:

    def __init__(
        self,
        gateway: ModelGateway,
        store: QdrantHybridStore,
    ):

        self.gateway = gateway
        self.store = store

    def build_index(
        self,
        scope: IndexScope,
        concepts: list[ConceptDocument],
        *,
        batch_size: int = 32,
    ) -> int:

        if not 1 <= batch_size <= 256:
            raise ValueError(
                "Invalid index batch size"
            )

        ids = [
            concept.concept_id
            for concept in concepts
        ]

        if len(set(ids)) != len(ids):
            raise ValueError(
                "Duplicate concept IDs"
            )

        total = 0

        for start in range(
            0,
            len(concepts),
            batch_size,
        ):

            batch = concepts[
                start:start + batch_size
            ]

            result = self.gateway.embed(
                [
                    concept.document
                    for concept in batch
                ]
            )

            records = [
                ConceptVectorRecord(
                    concept_id=concept.concept_id,
                    document=concept.document,
                    vector=vector,
                )
                for concept, vector
                in zip(
                    batch,
                    result.vectors,
                    strict=True,
                )
            ]

            total += self.store.upsert(
                scope,
                records,
            )

        return total

    def retrieve(
        self,
        scope: IndexScope,
        field_document: str,
        *,
        retrieval_top_k: int = 50,
        final_top_k: int = 10,
    ) -> list[RankedConcept]:

        if not (
            1 <= final_top_k
            <= retrieval_top_k
            <= 100
        ):
            raise ValueError(
                "Invalid pipeline retrieval limits"
            )

        encoded = self.gateway.embed(
            [field_document]
        )

        hits = self.store.search(
            scope,
            encoded.vectors[0],
            top_k=retrieval_top_k,
            prefetch_k=max(
                50,
                retrieval_top_k,
            ),
        )

        if not hits:
            return []

        candidates = [
            RerankCandidate(
                candidate_id=hit.concept_id,
                document=hit.document,
            )
            for hit in hits
        ]

        reranked = self.gateway.rerank(
            field_document,
            candidates,
            top_k=final_top_k,
        )

        hit_map = {
            hit.concept_id: hit
            for hit in hits
        }

        results = []

        for item in reranked.items:

            hit = hit_map[
                item.candidate_id
            ]

            results.append(
                RankedConcept(
                    concept_id=hit.concept_id,
                    document=hit.document,
                    retrieval_score=hit.score,
                    retrieval_rank=hit.rank,
                    reranker_score=item.score,
                    final_rank=item.rank,
                )
            )

        return results