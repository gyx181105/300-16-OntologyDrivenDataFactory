
"""Local embedding index with persistent concept-vector cache."""

import hashlib
import json
import os
import tempfile
from pathlib import Path

import httpx
import numpy as np

from odge.matching.model_assist import (
    embed,
    local_url,
)


class EmbeddingIndex:

    def __init__(
        self,
        snapshot,
        config,
        cache_dir,
        *,
        batch_size=32,
        model_revision="local-v1",
    ):
        self.snapshot = snapshot
        self.config = config
        self.batch_size = batch_size
        self.model_revision = model_revision

        if batch_size < 1:
            raise ValueError("Invalid batch size")

        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.concepts = list(snapshot.concepts)
        self.ids = [
            c.concept_id for c in self.concepts
        ]

        self.matrix = None

    def _cache_key(self):

        payload = {
            "ontology_id": self.snapshot.ontology_id,
            "ontology_version": self.snapshot.version,
            "model": self.config.model,
            "model_revision": self.model_revision,
            "base_url": local_url(
                self.config.base_url
            ),
            "dimension": self.config.dimension,
            "concepts": [
                c.model_dump(mode="json")
                for c in self.concepts
            ],
        }

        raw = json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")

        return hashlib.sha256(raw).hexdigest()

    def _cache_path(self):
        return (
            self.cache_dir
            / f"{self._cache_key()}.npz"
        )

    @staticmethod
    def _normalize(matrix):

        matrix = np.asarray(
            matrix,
            dtype=np.float32,
        )

        if matrix.ndim != 2:
            raise ValueError(
                "Expected a 2D embedding matrix"
            )

        if not np.isfinite(matrix).all():
            raise ValueError(
                "Invalid embedding values"
            )

        norms = np.linalg.norm(
            matrix,
            axis=1,
            keepdims=True,
        )

        return np.divide(
            matrix,
            norms,
            out=np.zeros_like(matrix),
            where=norms > 0,
        )

    def _validate(self, matrix):

        expected = (
            len(self.concepts),
            self.config.dimension,
        )

        if matrix.shape != expected:
            raise ValueError(
                f"Invalid embedding shape: "
                f"{matrix.shape}, expected {expected}"
            )

        return self._normalize(matrix)

    def load(self):

        path = self._cache_path()

        if not path.exists():
            return False

        try:
            with np.load(
                path,
                allow_pickle=False,
            ) as data:

                ids = data["ids"].tolist()

                if ids != self.ids:
                    return False

                self.matrix = self._validate(
                    data["matrix"]
                )

            return True

        except (OSError, ValueError, KeyError):
            return False

    def save(self):

        if self.matrix is None:
            raise RuntimeError(
                "Index not initialized"
            )

        path = self._cache_path()

        fd, temp_path = tempfile.mkstemp(
            suffix=".npz",
            dir=self.cache_dir,
        )

        os.close(fd)

        try:
            np.savez_compressed(
                temp_path,
                ids=np.asarray(
                    self.ids,
                    dtype=str,
                ),
                matrix=self.matrix,
            )

            os.replace(temp_path, path)

        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def build(self, *, force=False):

        if not self.config.enabled:
            raise RuntimeError(
                "Embedding is disabled"
            )

        if not force and self.load():
            return self

        if not self.concepts:
            self.matrix = np.empty(
                (0, self.config.dimension),
                dtype=np.float32,
            )
            return self

        texts = [
            " | ".join(
                (
                    c.label,
                    *c.aliases,
                    str(c.semantic_type),
                )
            )[:1024]
            for c in self.concepts
        ]

        vectors = []

        with httpx.Client(
            timeout=30,
            trust_env=False,
        ) as client:

            for start in range(
                0,
                len(texts),
                self.batch_size,
            ):
                batch = texts[
                    start:start + self.batch_size
                ]

                vectors.extend(
                    embed(
                        client,
                        self.config,
                        batch,
                    )
                )

        self.matrix = self._validate(
            np.asarray(vectors)
        )

        self.save()

        return self

    def search(
        self,
        text,
        *,
        physical_type=None,
        top_k=5,
        min_score=0.30,
    ):

        if top_k < 1:
            raise ValueError("Invalid top_k")

        if not self.config.enabled:
            return []

        if self.matrix is None:
            self.build()

        if not self.concepts:
            return []

        with httpx.Client(
            timeout=30,
            trust_env=False,
        ) as client:

            vectors = embed(
                client,
                self.config,
                [text[:512]],
            )

        query = self._normalize(vectors)[0]

        if len(query) != self.matrix.shape[1]:
            raise ValueError(
                "Embedding dimension mismatch"
            )

        if not np.any(query):
            return []

        scores = self.matrix @ query

        candidates = []

        for index, concept in enumerate(
            self.concepts
        ):

            if (
                physical_type is not None
                and concept.physical_types
                and physical_type
                not in concept.physical_types
            ):
                continue

            if not np.any(self.matrix[index]):
                continue

            score = float(
                np.clip(scores[index], -1, 1)
            )

            if score < min_score:
                continue

            candidates.append({
                "concept_id": concept.concept_id,
                "score": score,
            })

        candidates.sort(
            key=lambda item: (
                -item["score"],
                item["concept_id"],
            )
        )

        return candidates[:top_k]
