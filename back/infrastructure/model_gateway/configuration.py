"""
ODGE 2.0 统一模型配置管理。

职责：
1. 加载 configs/models.yaml 作为默认配置。
2. 合并 data/secrets/model_runtime.json（UI 可写）。
3. 密钥优先来自 runtime store，其次才是环境变量。
4. 禁止将密钥写入日志或公开 API 响应。
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

import yaml
from dotenv import load_dotenv
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    model_validator,
)

from .endpoints import (
    LOCAL_HTTP_PROVIDERS,
    LOCAL_PROCESS_PROVIDERS,
    requires_api_key,
    supports_base_url,
)
from .runtime_store import (
    deep_merge,
    get_stored_key,
    load_runtime,
    save_runtime,
)


BACK_DIR = Path(__file__).resolve().parents[2]

DEFAULT_CONFIG_PATH = (
    BACK_DIR / "configs" / "models.yaml"
)

ProviderName = Literal[
    "local",
    "ollama",
    "openai",
    "vllm",
    "llama_cpp",
    "siliconflow",
    "dashscope",
    "deepseek",
]

DEFAULT_ENV_BY_PROVIDER: dict[str, str] = {
    "openai": "OPENAI_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "dashscope": "DASHSCOPE_API_KEY",
    "siliconflow": "SILICONFLOW_API_KEY",
}


class ModelConfig(BaseModel):
    """单个模型配置。local / ollama 无需 API Key。"""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    provider: ProviderName

    model: str = Field(min_length=1)

    api_key_env: str | None = Field(
        default=None,
        pattern=r"^[A-Z][A-Z0-9_]*$",
    )

    base_url: str | None = None

    timeout_seconds: float = Field(
        default=120,
        gt=0,
        le=300,
    )

    batch_size: int = Field(
        default=16,
        ge=1,
        le=32,
    )

    max_tokens: int = Field(
        default=4096,
        ge=128,
        le=8192,
    )

    @model_validator(mode="after")
    def _require_api_key_env_for_remote(self):
        # local：进程内推理，禁止 HTTP endpoint / API Key。
        # ollama：本机 HTTP，允许 base_url（默认 11434），禁止 API Key。
        if self.provider == "local":
            if self.api_key_env is not None:
                raise ValueError(
                    "local provider must not set api_key_env"
                )
            if self.base_url is not None:
                raise ValueError(
                    "local provider must not set base_url"
                )
            return self

        if self.provider == "ollama":
            if self.api_key_env is not None:
                raise ValueError(
                    "ollama provider must not set api_key_env"
                )
            return self

        if supports_base_url(self.provider):
            # Optional; defaults applied at client init.
            return self

        # Cloud providers: fixed endpoints only.
        if self.base_url is not None:
            raise ValueError(
                f"base_url is not supported for {self.provider}"
            )
        return self

    def uses_api_key(self) -> bool:
        return requires_api_key(self.provider)

    def get_api_key(self, *, slot: str | None = None) -> SecretStr:
        """运行时读取密钥：store → env；本机服务可回落为 local。"""

        if slot:
            stored = get_stored_key(slot)
            if stored:
                try:
                    stored.encode("ascii")
                except UnicodeEncodeError as exc:
                    raise RuntimeError(
                        f"Stored API key for {slot} must be ASCII"
                    ) from exc
                return SecretStr(stored)

        env_name = self.api_key_env or DEFAULT_ENV_BY_PROVIDER.get(
            self.provider
        )
        if env_name:
            value = os.getenv(env_name, "").strip()
            if value:
                try:
                    value.encode("ascii")
                except UnicodeEncodeError as exc:
                    raise RuntimeError(
                        f"{env_name} must be an ASCII API key"
                    ) from exc
                return SecretStr(value)

        if self.provider in LOCAL_HTTP_PROVIDERS | LOCAL_PROCESS_PROVIDERS:
            return SecretStr("local")

        raise RuntimeError(
            f"Missing API key for {slot or self.model}; "
            "set it in 系统设置 → 模型设置"
        )

    def has_api_key(self, *, slot: str) -> bool:
        if not self.uses_api_key():
            # Optional keys for local HTTP still report configured if set.
            return bool(get_stored_key(slot))
        if get_stored_key(slot):
            return True
        env_name = self.api_key_env or DEFAULT_ENV_BY_PROVIDER.get(
            self.provider
        )
        if env_name:
            return bool(os.getenv(env_name, "").strip())
        return False

    def public_dict(self, *, slot: str) -> dict[str, Any]:
        data: dict[str, Any] = {
            "provider": self.provider,
            "model": self.model,
            "timeout_seconds": self.timeout_seconds,
            "batch_size": self.batch_size,
            "max_tokens": self.max_tokens,
            "requires_api_key": self.uses_api_key(),
            "api_key_configured": self.has_api_key(slot=slot),
        }
        if self.base_url is not None:
            data["base_url"] = self.base_url
        if self.api_key_env is not None:
            data["api_key_env"] = self.api_key_env
        return data


class EmbeddingConfig(ModelConfig):
    """Embedding 模型配置。"""

    dimension: int = Field(
        default=1024,
        ge=1,
        le=8192,
    )

    def public_dict(self, *, slot: str) -> dict[str, Any]:
        data = super().public_dict(slot=slot)
        data["dimension"] = self.dimension
        return data


class LocalInferenceConfig(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    enabled: bool = False


class SecurityConfig(BaseModel):
    """模型数据安全策略。"""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    external_api_enabled: bool = False

    synthetic_benchmark_allowed: bool = True

    raw_sample_export: bool = False

    sensitive_metadata_export: bool = False


class ModelsConfig(BaseModel):
    """完整模型网关配置。"""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    schema_version: str = "2.0.0"

    embedding: EmbeddingConfig

    reranker: ModelConfig

    semantic_llm: ModelConfig

    expert_llm: ModelConfig

    local_inference: LocalInferenceConfig = Field(
        default_factory=LocalInferenceConfig,
    )

    security: SecurityConfig = Field(
        default_factory=SecurityConfig,
    )

    def public_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "embedding": self.embedding.public_dict(slot="embedding"),
            "reranker": self.reranker.public_dict(slot="reranker"),
            "semantic_llm": self.semantic_llm.public_dict(
                slot="semantic_llm"
            ),
            "expert_llm": self.expert_llm.public_dict(slot="expert_llm"),
            "local_inference": {
                "enabled": self.local_inference.enabled,
            },
            "security": {
                "external_api_enabled": (
                    self.security.external_api_enabled
                ),
                "synthetic_benchmark_allowed": (
                    self.security.synthetic_benchmark_allowed
                ),
            },
            "source": {
                "defaults": str(DEFAULT_CONFIG_PATH),
                "runtime": "data/secrets/model_runtime.json",
            },
        }


def _read_yaml_defaults(
    path: Path,
) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(
            f"Model config not found: {path}"
        )
    if path.stat().st_size > 1024 * 1024:
        raise ValueError(
            "Model configuration is too large"
        )
    with path.open("r", encoding="utf-8") as file:
        content = yaml.safe_load(file)
    if not isinstance(content, dict):
        raise ValueError("Invalid model configuration")
    return content


def load_models_config(
    path: str | Path | None = None,
) -> ModelsConfig:
    load_dotenv(
        BACK_DIR / ".env",
        override=False,
    )

    config_path = (
        Path(path) if path is not None else DEFAULT_CONFIG_PATH
    )
    content = _read_yaml_defaults(config_path)
    runtime = load_runtime()
    if runtime["config"]:
        content = deep_merge(content, runtime["config"])

    for slot in (
        "embedding",
        "reranker",
        "semantic_llm",
        "expert_llm",
    ):
        slot_cfg = content.get(slot)
        if isinstance(slot_cfg, dict):
            provider = slot_cfg.get("provider")
            if provider not in LOCAL_HTTP_PROVIDERS:
                slot_cfg.pop("base_url", None)

    return ModelsConfig.model_validate(content)


def update_models_settings(
    payload: dict[str, Any],
) -> ModelsConfig:
    """
    保存 UI 提交的模型设置。

    payload 槽位可含 write-only 字段 api_key：
    - 省略：保留已有密钥
    - ""：清除该槽位密钥
    - 非空：覆盖密钥
    """

    load_dotenv(BACK_DIR / ".env", override=False)
    defaults = _read_yaml_defaults(DEFAULT_CONFIG_PATH)
    current = load_runtime()

    incoming = deepcopy_without_keys(payload)
    merged_config = deep_merge(
        deep_merge(defaults, current["config"]),
        incoming,
    )

    # Strip api_key_env from remote slots when managing via UI store,
    # so runtime no longer depends on env for those slots.
    for slot in (
        "embedding",
        "reranker",
        "semantic_llm",
        "expert_llm",
    ):
        slot_cfg = merged_config.get(slot)
        if isinstance(slot_cfg, dict):
            provider = slot_cfg.get("provider")
            if provider not in LOCAL_HTTP_PROVIDERS:
                # Persist explicit None so deep_merge strips stale localhost URLs.
                slot_cfg["base_url"] = None
            elif not slot_cfg.get("base_url"):
                slot_cfg.pop("base_url", None)
            if provider in LOCAL_PROCESS_PROVIDERS:
                slot_cfg.pop("api_key_env", None)
            elif "api_key_env" not in (payload.get(slot) or {}):
                slot_cfg.pop("api_key_env", None)

    # Validate merged config before writing.
    ModelsConfig.model_validate(merged_config)

    keys = dict(current["keys"])
    for slot in (
        "embedding",
        "reranker",
        "semantic_llm",
        "expert_llm",
    ):
        slot_payload = payload.get(slot)
        if not isinstance(slot_payload, dict):
            continue
        if "api_key" not in slot_payload:
            continue
        raw = slot_payload.get("api_key")
        if raw is None:
            keys.pop(slot, None)
            continue
        if not isinstance(raw, str):
            raise ValueError(f"{slot}.api_key must be a string")
        value = raw.strip()
        if not value:
            keys.pop(slot, None)
            continue
        try:
            value.encode("ascii")
        except UnicodeEncodeError as exc:
            raise ValueError(
                f"{slot}.api_key must be ASCII"
            ) from exc
        keys[slot] = value

        provider = (merged_config.get(slot) or {}).get("provider")
        if provider in LOCAL_PROCESS_PROVIDERS:
            keys.pop(slot, None)

    # Persist only overlay relative to defaults for readability? Keep full
    # merged slot configs for simpler reload.
    overlay = {
        key: merged_config[key]
        for key in (
            "embedding",
            "reranker",
            "semantic_llm",
            "expert_llm",
            "local_inference",
            "security",
        )
        if key in merged_config
    }
    save_runtime(config=overlay, keys=keys)
    return load_models_config()


def deepcopy_without_keys(payload: dict[str, Any]) -> dict[str, Any]:
    from copy import deepcopy

    cleaned = deepcopy(payload)
    for slot in (
        "embedding",
        "reranker",
        "semantic_llm",
        "expert_llm",
    ):
        slot_cfg = cleaned.get(slot)
        if isinstance(slot_cfg, dict):
            slot_cfg.pop("api_key", None)
            slot_cfg.pop("api_key_configured", None)
            slot_cfg.pop("requires_api_key", None)
    cleaned.pop("source", None)
    cleaned.pop("schema_version", None)
    return cleaned
