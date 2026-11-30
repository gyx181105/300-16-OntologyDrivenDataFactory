"""
ODGE 2.0 Qdrant 混合向量检索。

支持：
- Qdrant 本地持久化模式。
- 远程 Qdrant 服务模式。
- Dense + Sparse 双索引。
- RRF 混合召回。
- 项目与本体版本隔离。
- 模型索引版本过滤。

研发环境无需 Docker。
"""

import json
import uuid

from pathlib import Path

from pydantic import BaseModel, Field

from qdrant_client import QdrantClient
from qdrant_client import models

from infrastructure.model_gateway.contracts import (
    EmbeddingVector,
)


class IndexScope(BaseModel):
    """向量索引隔离范围。"""

    project_id: str = Field(min_length=1)

    ontology_id: str = Field(min_length=1)

    ontology_version: str = Field(min_length=1)

    index_revision: str = Field(min_length=1)


class ConceptVectorRecord(BaseModel):
    """待写入的本体概念向量。"""

    concept_id: str = Field(min_length=1)

    document: str = Field(min_length=1)

    vector: EmbeddingVector


class HybridSearchHit(BaseModel):
    """混合召回结果。"""

    concept_id: str

    document: str

    score: float

    rank: int


class QdrantHybridStore:

    DIMENSION = 1024

    def __init__(
        self,
        *,
        path: str | Path | None = None,
        url: str | None = None,
        api_key: str | None = None,
        collection: str = (
            "ontology_concepts_v2"
        ),
    ):

        if path is not None and url is not None:
            raise ValueError(
                "Choose local path or remote URL"
            )

        self.collection = collection

        if url:

            self.client = QdrantClient(
                url=url,
                api_key=api_key,
                timeout=30,
            )

        elif path is not None:

            directory = Path(path).resolve()

            directory.mkdir(
                parents=True,
                exist_ok=True,
            )

            self.client = QdrantClient(
                path=str(directory),
            )

        else:

            # 仅供临时开发和单元测试。
            self.client = QdrantClient(
                location=":memory:"
            )

        self._ensure_collection()

    def _ensure_collection(self):

        if self.client.collection_exists(
            self.collection
        ):

            info = self.client.get_collection(
                self.collection
            )

            params = info.config.params

            vectors = params.vectors

            if not isinstance(vectors, dict):
                raise RuntimeError(
                    "Expected named dense vectors"
                )

            dense = vectors.get("dense")

            if (
                dense is None
                or dense.size != self.DIMENSION
                or dense.distance != models.Distance.COSINE
            ):
                raise RuntimeError(
                    "Incompatible dense index schema"
                )

            if "sparse" not in (
                params.sparse_vectors or {}
            ):
                raise RuntimeError(
                    "Sparse index is missing"
                )

            return

        self.client.create_collection(
            collection_name=self.collection,

            vectors_config={
                "dense": models.VectorParams(
                    size=self.DIMENSION,
                    distance=models.Distance.COSINE,
                )
            },

            sparse_vectors_config={
                "sparse": models.SparseVectorParams()
            },
        )

    @staticmethod
    def _point_id(
        scope: IndexScope,
        concept_id: str,
    ) -> str:

        identity = json.dumps(
            [
                scope.project_id,
                scope.ontology_id,
                scope.ontology_version,
                scope.index_revision,
                concept_id,
            ],
            ensure_ascii=False,
        )

        return str(
            uuid.uuid5(
                uuid.NAMESPACE_URL,
                identity,
            )
        )

    @staticmethod
    def _scope_filter(
        scope: IndexScope,
    ) -> models.Filter:

        return models.Filter(
            must=[
                models.FieldCondition(
                    key=key,
                    match=models.MatchValue(
                        value=value,
                    ),
                )
                for key, value
                in scope.model_dump().items()
            ]
        )

    @staticmethod
    def _sparse_vector(
        sparse: dict[int, float],
    ) -> models.SparseVector:

        indices = sorted(sparse)

        return models.SparseVector(
            indices=indices,
            values=[
                sparse[index]
                for index in indices
            ],
        )

    def upsert(
        self,
        scope: IndexScope,
        records: list[ConceptVectorRecord],
    ) -> int:

        if not records:
            return 0

        ids = [
            record.concept_id
            for record in records
        ]

        if len(set(ids)) != len(ids):
            raise ValueError(
                "Duplicate concept IDs"
            )

        points = []

        for record in records:

            if len(record.vector.dense) != self.DIMENSION:
                raise ValueError(
                    "Invalid vector dimension"
                )

            vector = {
                "dense": record.vector.dense,
            }

            if record.vector.sparse:

                vector["sparse"] = (
                    self._sparse_vector(
                        record.vector.sparse
                    )
                )

            payload = {
                **scope.model_dump(),
                "concept_id": record.concept_id,
                "document": record.document,
            }

            points.append(
                models.PointStruct(
                    id=self._point_id(
                        scope,
                        record.concept_id,
                    ),
                    vector=vector,
                    payload=payload,
                )
            )

        # 分批写入，控制单次请求大小。
        for start in range(
            0,
            len(points),
            128,
        ):

            self.client.upsert(
                collection_name=self.collection,
                points=points[start:start + 128],
                wait=True,
            )

        return len(points)

    def search(
        self,
        scope: IndexScope,
        query: EmbeddingVector,
        *,
        top_k: int = 20,
        prefetch_k: int = 50,
    ) -> list[HybridSearchHit]:

        if len(query.dense) != self.DIMENSION:
            raise ValueError(
                "Invalid query vector dimension"
            )

        if not 1 <= top_k <= prefetch_k <= 500:
            raise ValueError(
                "Invalid retrieval limits"
            )

        scope_filter = self._scope_filter(
            scope
        )

        if query.sparse:

            response = self.client.query_points(
                collection_name=self.collection,

                prefetch=[
                    models.Prefetch(
                        query=query.dense,
                        using="dense",
                        filter=scope_filter,
                        limit=prefetch_k,
                    ),
                    models.Prefetch(
                        query=self._sparse_vector(
                            query.sparse
                        ),
                        using="sparse",
                        filter=scope_filter,
                        limit=prefetch_k,
                    ),
                ],

                query=models.FusionQuery(
                    fusion=models.Fusion.RRF
                ),

                query_filter=scope_filter,

                limit=top_k,

                with_payload=True,
            )

        else:

            response = self.client.query_points(
                collection_name=self.collection,
                query=query.dense,
                using="dense",
                query_filter=scope_filter,
                limit=top_k,
                with_payload=True,
            )

        results = []

        for index, point in enumerate(
            response.points
        ):

            payload = point.payload or {}

            # 再次验证索引范围，
            # 避免错误范围的候选进入业务层。
            for key, value in scope.model_dump().items():

                if payload.get(key) != value:
                    raise RuntimeError(
                        "Index scope mismatch"
                    )

            results.append(
                HybridSearchHit(
                    concept_id=payload["concept_id"],
                    document=payload["document"],
                    score=float(point.score),
                    rank=index + 1,
                )
            )

        return results

    def close(self):
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):
        self.close()