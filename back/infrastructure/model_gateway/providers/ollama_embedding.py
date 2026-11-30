"""
ODGE 2.0 Ollama Embedding 适配器。

仅允许本机 Ollama（127.0.0.1 / localhost）。
使用原生 /api/embed，返回稠密向量；不伪造 sparse。
"""

import time
from urllib.parse import urlparse

import httpx
import numpy as np

from ..configuration import EmbeddingConfig
from ..contracts import (
    EmbeddingResult,
    EmbeddingVector,
    ModelIdentity,
    ModelPrecision,
    ModelProvider,
    ModelTask,
)


ALLOWED_OLLAMA_HOSTS = frozenset(
    {"127.0.0.1", "localhost"}
)

DEFAULT_OLLAMA_BASE_URL = "http://127.0.0.1:11434"


def normalize_ollama_base_url(base_url: str | None) -> str:
    """返回 Ollama 原生 API 根地址（不含 /v1）。"""

    raw = (base_url or DEFAULT_OLLAMA_BASE_URL).strip().rstrip("/")
    parsed = urlparse(raw)
    if parsed.scheme != "http":
        raise ValueError("Ollama base_url must use http")
    if parsed.hostname not in ALLOWED_OLLAMA_HOSTS:
        raise ValueError(
            "Ollama base_url host must be localhost"
        )
    path = parsed.path.rstrip("/")
    if path not in ("", "/", "/v1"):
        raise ValueError(
            "Ollama base_url path must be empty or /v1"
        )
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Invalid Ollama base_url")
    port = parsed.port or 11434
    host = parsed.hostname
    return f"http://{host}:{port}"


class OllamaEmbeddingProvider:

    def __init__(
        self,
        config: EmbeddingConfig,
        *,
        base_url: str | None = None,
    ):
        if config.provider != "ollama":
            raise ValueError(
                "Unsupported embedding provider"
            )

        self.config = config
        self.base_url = normalize_ollama_base_url(
            base_url or config.base_url
        )
        self.identity = ModelIdentity(
            model_id=f"ollama:{config.model}",
            model_name=config.model,
            provider=ModelProvider.OLLAMA,
            task=ModelTask.EMBEDDING,
            precision=ModelPrecision.UNKNOWN,
        )
        self.client = httpx.Client(
            timeout=httpx.Timeout(
                config.timeout_seconds,
                connect=10,
            ),
            follow_redirects=False,
            trust_env=False,
            limits=httpx.Limits(
                max_connections=4,
                max_keepalive_connections=2,
            ),
        )

    def close(self) -> None:
        self.client.close()

    def _normalize(self, values: list) -> list[float]:
        vector = np.asarray(values, dtype=np.float32)
        if vector.shape != (self.config.dimension,):
            raise RuntimeError(
                "Embedding dimension mismatch"
            )
        if not np.isfinite(vector).all():
            raise RuntimeError("Invalid embedding vector")
        norm = float(np.linalg.norm(vector))
        if norm <= 0 or not np.isfinite(norm):
            raise RuntimeError("Invalid embedding norm")
        return (vector / norm).tolist()

    def encode(self, documents: list[str]) -> EmbeddingResult:
        started = time.perf_counter()
        if len(documents) > 2048:
            raise ValueError("Too many embedding documents")
        for document in documents:
            if (
                not isinstance(document, str)
                or not document.strip()
                or len(document) > 32768
            ):
                raise ValueError("Invalid embedding document")

        vectors: list[EmbeddingVector] = []
        batch_size = self.config.batch_size
        for start in range(0, len(documents), batch_size):
            batch = documents[start:start + batch_size]
            try:
                response = self.client.post(
                    f"{self.base_url}/api/embed",
                    json={
                        "model": self.config.model,
                        "input": batch,
                    },
                )
                response.raise_for_status()
            except httpx.ConnectError as exc:
                raise RuntimeError(
                    f"Ollama is not reachable at {self.base_url}; "
                    f"start Ollama and run: ollama pull {self.config.model}"
                ) from exc
            except httpx.HTTPStatusError as exc:
                detail = (exc.response.text or "")[:200]
                raise RuntimeError(
                    f"Ollama embed failed for model {self.config.model}: "
                    f"{exc.response.status_code} {detail}"
                ) from exc
            payload = response.json()
            embeddings = payload.get("embeddings")
            if not isinstance(embeddings, list):
                raise RuntimeError("Invalid Ollama embed response")
            if len(embeddings) != len(batch):
                raise RuntimeError("Embedding count mismatch")
            for item in embeddings:
                if not isinstance(item, list):
                    raise RuntimeError("Invalid embedding vector")
                vectors.append(
                    EmbeddingVector(
                        dense=self._normalize(item),
                        sparse={},
                    )
                )

        return EmbeddingResult(
            model=self.identity,
            dimension=self.config.dimension,
            vectors=vectors,
            elapsed_seconds=time.perf_counter() - started,
        )
