"""
ODGE 2.0 统一模型配置管理。

职责：
1. 加载 configs/models.yaml。
2. 加载 back/.env 环境变量。
3. 验证模型配置。
4. 管理 API Key。
5. 禁止将密钥写入日志或模型配置。
6. 默认禁止外部模型访问。
"""

import os

from pathlib import Path
from typing import Literal

import yaml

from dotenv import load_dotenv
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
)


BACK_DIR = Path(__file__).resolve().parents[2]

DEFAULT_CONFIG_PATH = (
    BACK_DIR / "configs" / "models.yaml"
)


class ModelConfig(BaseModel):
    """单个远程模型配置。"""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    provider: Literal[
        "siliconflow",
        "dashscope",
        "deepseek",
    ]

    model: str = Field(min_length=1)

    api_key_env: str = Field(
        pattern=r"^[A-Z][A-Z0-9_]*$"
    )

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

    def get_api_key(self) -> SecretStr:
        """运行时读取密钥，不将密钥持久化。"""

        value = os.getenv(
            self.api_key_env,
            "",
        ).strip()

        if not value:
            raise RuntimeError(
                f"Missing environment variable: "
                f"{self.api_key_env}"
            )

        return SecretStr(value)


class EmbeddingConfig(ModelConfig):
    """Embedding 模型配置。"""

    dimension: int = Field(
        default=1024,
        ge=1,
        le=8192,
    )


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


def load_models_config(
    path: str | Path | None = None,
) -> ModelsConfig:

    # 已经存在的系统环境变量优先，
    # 不使用 .env 覆盖系统注入的密钥。
    load_dotenv(
        BACK_DIR / ".env",
        override=False,
    )

    config_path = (
        Path(path)
        if path is not None
        else DEFAULT_CONFIG_PATH
    )

    if not config_path.is_file():
        raise FileNotFoundError(
            f"Model config not found: {config_path}"
        )

    if config_path.stat().st_size > 1024 * 1024:
        raise ValueError(
            "Model configuration is too large"
        )

    with config_path.open(
        "r",
        encoding="utf-8",
    ) as file:

        content = yaml.safe_load(file)

    if not isinstance(content, dict):
        raise ValueError(
            "Invalid model configuration"
        )

    return ModelsConfig.model_validate(
        content
    )