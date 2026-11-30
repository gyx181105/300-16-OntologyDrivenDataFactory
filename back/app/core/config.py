
"""
ODGE 全局配置中心。

负责管理：
1. 应用基础配置
2. 元数据库配置
3. 数据存储配置
4. 大语言模型配置
5. Embedding 模型配置
6. 本体知识服务配置
7. 数据治理引擎配置
8. 日志配置
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


# ============================================================
# 项目基础路径
# ============================================================

BACK_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACK_DIR.parent


# ============================================================
# 01. 应用配置
# ============================================================

class AppConfig(BaseModel):
    """应用基础配置。"""

    name: str = "ODGE"
    full_name: str = "Ontology-Driven Governance Engine"
    version: str = "0.1.0"

    environment: Literal[
        "development",
        "testing",
        "production",
    ] = "development"

    debug: bool = False

    host: str = "127.0.0.1"
    port: int = Field(default=8316, ge=1, le=65535)

    api_prefix: str = "/api/v1"

    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3316",
            "http://127.0.0.1:3316",
        ]
    )


# ============================================================
# 02. 数据库配置
# ============================================================

class DatabaseConfig(BaseModel):
    """元数据库配置。"""

    path: Path = BACK_DIR / "data" / "metadata" / "odge.db"

    echo: bool = False

    @property
    def url(self) -> str:
        """生成 SQLAlchemy 异步数据库连接地址。"""

        return f"sqlite+aiosqlite:///{self.path.resolve().as_posix()}"


# ============================================================
# 03. 数据存储配置
# ============================================================

class StorageConfig(BaseModel):
    """数据存储路径配置。"""

    root: Path = BACK_DIR / "data"

    max_upload_size_mb: int = Field(
        default=500,
        gt=0,
    )

    allowed_extensions: list[str] = Field(
        default_factory=lambda: [
            ".csv",
            ".xlsx",
            ".json",
            ".jsonl",
            ".parquet",
        ]
    )

    @property
    def raw_dir(self) -> Path:
        return self.root / "raw"

    @property
    def staging_dir(self) -> Path:
        return self.root / "staging"

    @property
    def processed_dir(self) -> Path:
        return self.root / "processed"

    @property
    def quarantine_dir(self) -> Path:
        return self.root / "quarantine"

    @property
    def datasets_dir(self) -> Path:
        return self.root / "datasets"

    @property
    def metadata_dir(self) -> Path:
        return self.root / "metadata"

    @property
    def ontology_dir(self) -> Path:
        return self.root / "ontology"

    @property
    def indexes_dir(self) -> Path:
        return self.root / "indexes"

    @property
    def artifacts_dir(self) -> Path:
        return self.root / "artifacts"

    @property
    def exports_dir(self) -> Path:
        return self.root / "exports"

    @property
    def cache_dir(self) -> Path:
        return self.root / "cache"

    @property
    def logs_dir(self) -> Path:
        return self.root / "logs"

    @property
    def tmp_dir(self) -> Path:
        return self.root / "tmp"

    def directories(self) -> tuple[Path, ...]:
        """返回系统需要初始化的数据目录。"""

        return (
            self.raw_dir,
            self.staging_dir,
            self.processed_dir,
            self.quarantine_dir,
            self.datasets_dir,
            self.metadata_dir,
            self.ontology_dir,
            self.indexes_dir,
            self.artifacts_dir,
            self.exports_dir,
            self.cache_dir,
            self.logs_dir,
            self.tmp_dir,
        )


# ============================================================
# 04. 大语言模型配置
# ============================================================

class LLMConfig(BaseModel):
    """大语言模型服务配置。"""

    enabled: bool = False

    provider: Literal[
        "llama_cpp",
        "openai_compatible",
        "vllm",
    ] = "llama_cpp"

    base_url: str = "http://127.0.0.1:8080/v1"

    model: str = "Qwen2.5-3B-Instruct"

    api_key: SecretStr | None = None

    temperature: float = Field(
        default=0.1,
        ge=0,
        le=2,
    )

    max_tokens: int = Field(
        default=2048,
        gt=0,
    )

    timeout_seconds: float = Field(
        default=120.0,
        gt=0,
    )

    max_retries: int = Field(
        default=2,
        ge=0,
        le=5,
    )


# ============================================================
# 05. Embedding 配置
# ============================================================

class EmbeddingConfig(BaseModel):
    """语义向量模型配置。"""

    enabled: bool = False

    provider: Literal[
        "local",
        "openai_compatible",
    ] = "local"

    base_url: str = "http://127.0.0.1:8081/v1"

    model: str = "BAAI/bge-small-zh-v1.5"

    dimension: int = Field(
        default=512,
        gt=0,
    )

    device: Literal[
        "cpu",
        "mps",
        "cuda",
    ] = "cpu"

    batch_size: int = Field(
        default=32,
        gt=0,
    )

    normalize: bool = True


# ============================================================
# 06. 本体知识服务配置
# ============================================================

class OntologyConfig(BaseModel):
    """本体及 KEE 知识服务配置。"""

    provider: Literal[
        "local",
        "kee",
    ] = "local"

    local_path: Path = (
        BACK_DIR / "data" / "ontology"
    )

    kee_base_url: str = "http://127.0.0.1:8001"

    kee_api_key: SecretStr | None = None

    ontology_id: str = "medical"

    ontology_version: str = "0.1.0"

    timeout_seconds: float = Field(
        default=30.0,
        gt=0,
    )


# ============================================================
# 07. ODGE 核心引擎配置
# ============================================================

class EngineConfig(BaseModel):
    """数据治理核心引擎配置。"""

    # 数据画像
    profile_sample_size: int = Field(
        default=10000,
        gt=0,
    )

    profile_batch_size: int = Field(
        default=64,
        gt=0,
    )

    # 语义候选匹配
    matching_top_k: int = Field(
        default=5,
        ge=1,
        le=100,
    )

    candidate_min_score: float = Field(
        default=0.60,
        ge=0,
        le=1,
    )

    high_confidence_threshold: float = Field(
        default=0.95,
        ge=0,
        le=1,
    )

    # 并行处理
    max_workers: int = Field(
        default=4,
        ge=1,
        le=64,
    )

    # DuckDB 计算资源
    duckdb_threads: int = Field(
        default=4,
        ge=1,
    )

    duckdb_memory_limit: str = "2GB"

    # 治理安全策略
    require_human_review: bool = True


# ============================================================
# 08. 日志配置
# ============================================================

class LoggingConfig(BaseModel):
    """系统日志配置。"""

    level: Literal[
        "DEBUG",
        "INFO",
        "WARNING",
        "ERROR",
        "CRITICAL",
    ] = "INFO"

    rotation: str = "20 MB"
    retention: str = "14 days"

    compression: str = "zip"

    enable_console: bool = True
    enable_file: bool = True


# ============================================================
# 全局配置对象
# ============================================================

class Settings(BaseSettings):
    """ODGE 全局配置入口。"""

    model_config = SettingsConfigDict(
        env_file=BACK_DIR / ".env",
        env_file_encoding="utf-8",
        env_prefix="ODGE_",
        env_nested_delimiter="__",
        case_sensitive=False,
        extra="ignore",
    )

    app: AppConfig = Field(
        default_factory=AppConfig
    )

    database: DatabaseConfig = Field(
        default_factory=DatabaseConfig
    )

    storage: StorageConfig = Field(
        default_factory=StorageConfig
    )

    llm: LLMConfig = Field(
        default_factory=LLMConfig
    )

    embedding: EmbeddingConfig = Field(
        default_factory=EmbeddingConfig
    )

    ontology: OntologyConfig = Field(
        default_factory=OntologyConfig
    )

    engine: EngineConfig = Field(
        default_factory=EngineConfig
    )

    logging: LoggingConfig = Field(
        default_factory=LoggingConfig
    )


# ============================================================
# 配置访问入口
# ============================================================

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """加载并缓存全局配置。"""

    return Settings()


# ============================================================
# 运行目录初始化
# ============================================================

def initialize_directories(
    settings: Settings | None = None,
) -> None:
    """显式创建系统运行所需的数据目录。"""

    settings = settings or get_settings()

    for directory in settings.storage.directories():
        directory.mkdir(
            parents=True,
            exist_ok=True,
        )

    settings.database.path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if settings.ontology.provider == "local":
        settings.ontology.local_path.mkdir(
            parents=True,
            exist_ok=True,
        )
