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

from .lexical import BM25Retriever, LexicalDocument
from .fusion import RRFFusion, RetrievalEvidence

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

    evidence: list[dict] = Field(default_factory=list)


class HybridRetrievalPipeline:

    def __init__(
        self,
        gateway: ModelGateway,
        store: QdrantHybridStore,
        index_manager=None,
    ):

        self.gateway = gateway
        self.store = store
        self.index_manager = index_manager
        self._indexes = {}
        self._fusion = RRFFusion()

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

        key = scope.model_dump_json()
        if key in self._indexes:
            raise ValueError('Use a new index revision')
        if self.store.client.count(collection_name=self.store.collection, count_filter=self.store._scope_filter(scope), exact=True).count:
            raise ValueError('Index revision already exists; use a new revision')
        if not concepts:
            raise ValueError('Empty ontology index')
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

        if self.index_manager is not None:
            self.index_manager.publish(scope, self.gateway.config.embedding.model_dump(mode='json'), concepts)
        self._indexes[key] = BM25Retriever([LexicalDocument(x.concept_id, x.document) for x in concepts])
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

        # 仅使用当前进程已完整构建的索引，避免读取半成品或旧模型向量。
        lexical = self._indexes.get(scope.model_dump_json())
        if lexical is None and self.index_manager is not None:
            docs = self.index_manager.load(scope, self.gateway.config.embedding.model_dump(mode="json"))
            count = self.store.client.count(collection_name=self.store.collection, count_filter=self.store._scope_filter(scope), exact=True).count
            if count != len(docs):
                raise RuntimeError("Incomplete vector index")
            lexical = BM25Retriever([LexicalDocument(**doc) for doc in docs])
            self._indexes[scope.model_dump_json()] = lexical
        if lexical is None:
            raise RuntimeError('Build a fresh index revision before retrieval')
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

        lexical_hits = lexical.search(field_document, top_k=retrieval_top_k)
        documents = {x.concept_id: x.document for x in lexical.documents}
        evidence = [
            RetrievalEvidence("dense", x.concept_id, x.rank, x.score)
            for x in hits
        ] + [
            RetrievalEvidence("lexical", x.concept_id, x.rank, x.score)
            for x in lexical_hits
        ]
        for hit in hits:
            if documents.get(hit.concept_id) != hit.document:
                raise RuntimeError("Index document mismatch")
        fused = self._fusion.fuse(evidence, top_k=retrieval_top_k)
        if not fused:
            return []
        reranked = self.gateway.rerank(
            field_document,
            [RerankCandidate(candidate_id=x.concept_id, document=documents[x.concept_id]) for x in fused],
            top_k=final_top_k,
        )
        by_id = {x.concept_id: x for x in fused}
        return [
            RankedConcept(
                concept_id=item.candidate_id,
                document=documents[item.candidate_id],
                retrieval_score=by_id[item.candidate_id].score,
                retrieval_rank=by_id[item.candidate_id].rank,
                reranker_score=item.score,
                final_rank=item.rank,
                evidence=[{"channel": e.channel, "rank": e.rank, "score": e.score} for e in by_id[item.candidate_id].evidence],
            )
            for item in reranked.items
        ]
