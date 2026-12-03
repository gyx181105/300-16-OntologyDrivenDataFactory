"""
ODGE 2.0 Model Gateway。

API First 模型网关。

统一管理：
1. Embedding API
2. Reranker API
3. Qwen Semantic API
4. DeepSeek Expert API
5. 模型配置
6. 数据安全策略
7. API 资源生命周期
8. 调用统计

当前外部模型仅允许可信合成数据任务使用。
"""

import threading
import time
from functools import wraps

def observed(slot):
    """记录网关逻辑调用与缓存命中，不记录请求内容。"""
    def decorate(fn):
        @wraps(fn)
        def wrapped(self, *args, **kwargs):
            with self._lock:
                started=time.perf_counter()
                hits=self.cache_hits
                failed=0
                try:
                    return fn(self,*args,**kwargs)
                except Exception:
                    failed=1
                    raise
                finally:
                    stats=self._observations.setdefault(slot, {"calls":0,"failed":0,"cache_hits":0,"elapsed_seconds":0.0})
                    stats["calls"]+=1
                    stats["failed"]+=failed
                    stats["cache_hits"]+=self.cache_hits-hits
                    stats["elapsed_seconds"]+=time.perf_counter()-started
        return wrapped
    return decorate


from enum import StrEnum

from .configuration import (
    ModelConfig,
    ModelsConfig,
    load_models_config,
)
from .endpoints import is_local_runtime

from .contracts import (
    EmbeddingResult,
    RerankCandidate,
    RerankResult,
)

from .providers.api_client import (
    ModelAPIClient,
)

from .providers.embedding_api import (
    EmbeddingAPIProvider,
)

from .providers.reranker_api import (
    RerankerAPIProvider,
)

from .providers.bge import BGEM3Provider

from .providers.reranker import BGERerankerProvider

from .providers.ollama_embedding import (
    OllamaEmbeddingProvider,
)

from .providers.openai_compatible import (
    OpenAICompatibleProvider,
)


class DataClassification(StrEnum):

    SYNTHETIC = "synthetic"

    INTERNAL = "internal"

    SENSITIVE = "sensitive"


class ModelGateway:

    def __init__(
        self,
        config: ModelsConfig | None = None,
        *,
        cache=None,
        cache_scope: str | None = None,
        classification: DataClassification = (
            DataClassification.INTERNAL
        ),
    ):

        self.config = (
            config
            or load_models_config()
        )

        # 数据分类应由可信任务服务确定，
        # 不能直接信任前端传入的分类。
        self._classification = classification
        if cache is not None and not cache_scope:
            raise ValueError('Cache scope required')
        self._cache = cache
        self._cache_scope = cache_scope
        self._observations = {}
        self.cache_hits = 0
        self.cache_misses = 0

        self._clients = {}

        self._embedding = None

        self._reranker = None

        self._semantic_llm = None

        self._expert_llm = None

        self._closed = False

        self._lock = threading.RLock()

    def _ensure_open(self):

        if self._closed:
            raise RuntimeError(
                "Model gateway is closed"
            )

    def _authorize_external(self):
        """
        所有外部模型调用统一经过安全检查。

        Embedding 和 Reranker 同样可能传输
        敏感业务元数据，不能绕过安全策略。
        """

        self._ensure_open()

        security = self.config.security

        if not security.external_api_enabled:
            raise PermissionError(
                "External API access is disabled"
            )

        # 合成基准仍受单独开关约束；真实业务数据在显式启用外部 API 后可出站。
        if (
            self._classification
            is DataClassification.SYNTHETIC
            and not security.synthetic_benchmark_allowed
        ):
            raise PermissionError(
                "Synthetic benchmark is disabled"
            )

    def _get_client(
        self,
        config: ModelConfig,
        *,
        slot: str,
    ) -> ModelAPIClient:

        key = (
            slot,
            config.provider,
            config.base_url,
            config.api_key_env,
            config.timeout_seconds,
        )

        if key not in self._clients:

            self._clients[key] = ModelAPIClient(
                provider=config.provider,
                api_key=config.get_api_key(slot=slot),
                base_url=config.base_url,
                timeout=config.timeout_seconds,
                slot=slot,
                model=config.model,
            )

        return self._clients[key]

    def _cached(self, task, config, payload, call, schema=None):
        # 必须先授权，包括缓存命中；缓存仅供可信合成任务。
        self._authorize_external()
        if self._cache is None:
            return call()
        key = self._cache.key(self._cache_scope,
            config.model_dump(mode="json"), "v2:" + task, payload)
        value = self._cache.get(key)
        if value is not None:
            self.cache_hits += 1
            return schema.model_validate(value) if schema else value
        self.cache_misses += 1
        result = call()
        self._cache.put(key, result.model_dump(mode="json") if schema else result)
        return result

    def _resolve_runtime(
        self,
        config: ModelConfig,
    ) -> str:
        """返回 local / ollama / openai_compat / remote。"""

        self._ensure_open()

        if config.provider == "local":
            if not self.config.local_inference.enabled:
                raise PermissionError(
                    "Local inference is disabled"
                )
            return "local"

        if config.provider == "ollama":
            return "ollama"

        if is_local_runtime(config.provider):
            # vllm / llama_cpp：本机 OpenAI 兼容，无需云 API 授权。
            return "openai_compat"

        self._authorize_external()
        return "remote"

    def _cached_local(
        self,
        task: str,
        config: ModelConfig,
        payload,
        call,
        schema=None,
    ):
        if self._cache is None:
            return call()
        key = self._cache.key(
            self._cache_scope,
            config.model_dump(mode="json"),
            f"v2:{task}",
            payload,
        )
        value = self._cache.get(key)
        if value is not None:
            self.cache_hits += 1
            return (
                schema.model_validate(value)
                if schema is not None
                else value
            )
        self.cache_misses += 1
        result = call()
        self._cache.put(
            key,
            (
                result.model_dump(mode="json")
                if schema is not None
                else result
            ),
        )
        return result

    @observed("embedding")
    def embed(
        self,
        documents: list[str],
    ) -> EmbeddingResult:

        with self._lock:

            config = self.config.embedding
            mode = self._resolve_runtime(config)

            if self._embedding is None:

                if mode == "ollama":
                    self._embedding = (
                        OllamaEmbeddingProvider(config)
                    )
                elif mode == "local":
                    self._embedding = BGEM3Provider(
                        model_name=config.model,
                        batch_size=config.batch_size,
                    )
                else:
                    self._embedding = (
                        EmbeddingAPIProvider(
                            config,
                            self._get_client(
                                config, slot="embedding"
                            ),
                        )
                    )

            call = lambda: self._embedding.encode(documents)

            if mode in {"local", "ollama", "openai_compat"}:
                return self._cached_local(
                    "embedding",
                    config,
                    documents,
                    call,
                    EmbeddingResult,
                )

            return self._cached(
                "embedding",
                config,
                documents,
                call,
                EmbeddingResult,
            )

    @observed("reranker")
    def rerank(
        self,
        query: str,
        candidates: list[RerankCandidate],
        *,
        top_k: int = 10,
    ) -> RerankResult:

        with self._lock:

            config = self.config.reranker
            mode = self._resolve_runtime(config)

            if self._reranker is None:

                if mode == "local":
                    self._reranker = BGERerankerProvider(
                        model_name=config.model,
                        batch_size=min(config.batch_size, 8),
                    )
                elif mode == "ollama":
                    raise ValueError(
                        "Ollama does not support rerank"
                    )
                else:
                    self._reranker = (
                        RerankerAPIProvider(
                            config,
                            self._get_client(
                                config, slot="reranker"
                            ),
                        )
                    )

            call = lambda: self._reranker.rerank(
                query, candidates, top_k=top_k
            )
            payload = [
                query,
                [x.model_dump(mode="json") for x in candidates],
                top_k,
            ]

            if mode == "local":
                return self._cached_local(
                    "rerank",
                    config,
                    payload,
                    call,
                    RerankResult,
                )

            return self._cached(
                "rerank",
                config,
                payload,
                call,
                RerankResult,
            )

    @observed("semantic_llm")
    def reason_semantic(
        self,
        system_prompt: str,
        payload: dict,
    ) -> dict:

        with self._lock:

            config = self.config.semantic_llm
            mode = self._resolve_runtime(config)

            if self._semantic_llm is None:

                self._semantic_llm = (
                    OpenAICompatibleProvider(
                        config,
                        self._get_client(
                            config, slot="semantic_llm"
                        ),
                    )
                )

            call = lambda: self._semantic_llm.complete_json(
                system_prompt, payload
            )
            body = [system_prompt, payload]
            if mode in {"ollama", "openai_compat"}:
                return self._cached_local(
                    "semantic",
                    config,
                    body,
                    call,
                    None,
                )
            return self._cached(
                "semantic", config, body, call
            )

    @observed("expert_llm")
    def reason_expert(
        self,
        system_prompt: str,
        payload: dict,
    ) -> dict:

        with self._lock:

            config = self.config.expert_llm
            mode = self._resolve_runtime(config)

            if self._expert_llm is None:

                self._expert_llm = (
                    OpenAICompatibleProvider(
                        config,
                        self._get_client(
                            config, slot="expert_llm"
                        ),
                    )
                )

            call = lambda: self._expert_llm.complete_json(
                system_prompt, payload
            )
            body = [system_prompt, payload]
            if mode in {"ollama", "openai_compat"}:
                return self._cached_local(
                    "expert",
                    config,
                    body,
                    call,
                    None,
                )
            return self._cached(
                "expert", config, body, call
            )

    def observation_snapshot(self):
        with self._lock:
            return {"slots": {slot: dict(stats) for slot,stats in self._observations.items()},
                    "http": self.usage_report()}

    def usage_report(self) -> list[dict]:

        with self._lock:

            return [
                {
                    "slot": key[0],
                    "provider": key[1],
                    **client.usage_report(),
                }
                for key, client
                in self._clients.items()
            ]

    def close(self):

        with self._lock:

            if self._closed:
                return

            for client in self._clients.values():
                client.close()

            self._clients.clear()

            embedding = self._embedding
            if embedding is not None and hasattr(
                embedding, "close"
            ):
                embedding.close()

            self._embedding = None

            self._reranker = None

            self._semantic_llm = None

            self._expert_llm = None

            self._closed = True

    def __enter__(self):

        self._ensure_open()

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):

        self.close()