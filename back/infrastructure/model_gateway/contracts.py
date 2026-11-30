"""
ODGE 2.0 统一模型数据协议。

模型提供方与业务算法之间的标准契约。

业务层不直接依赖 BGE、Qwen、DeepSeek
或其他第三方模型的原始返回格式。
"""

from enum import StrEnum
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field


class ModelTask(StrEnum):
    """模型任务类型。"""

    EMBEDDING = "embedding"
    RERANK = "rerank"
    REASONING = "reasoning"
    


class ModelProvider(StrEnum):
    """支持的模型提供方。"""

    FLAGEMBEDDING = "flagembedding"
    LLAMA_CPP = "llama_cpp"
    DEEPSEEK = "deepseek"
    VLLM = "vllm"
    MLX = "mlx"
    OLLAMA = "ollama"
    OPENAI = "openai"
    SILICONFLOW = "siliconflow"
    DASHSCOPE = "dashscope"
    TRANSFORMERS = "transformers"


class ModelPrecision(StrEnum):
    """模型运行精度。"""

    FP32 = "fp32"
    FP16 = "fp16"
    BF16 = "bf16"
    INT8 = "int8"
    INT4 = "int4"
    UNKNOWN = "unknown"


class QuantizationFormat(StrEnum):
    """量化模型格式。"""

    NONE = "none"
    GGUF = "gguf"
    AWQ = "awq"
    GPTQ = "gptq"
    NF4 = "nf4"


class ModelIdentity(BaseModel):
    """模型身份及版本信息。"""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    model_id: str = Field(min_length=1)
    model_name: str = Field(min_length=1)

    provider: ModelProvider
    task: ModelTask

    revision: str | None = None

    precision: ModelPrecision = ModelPrecision.FP32

    quantization: QuantizationFormat = (
        QuantizationFormat.NONE
    )


class EmbeddingVector(BaseModel):
    """统一向量表示。

    支持 BGE-M3 的稠密与稀疏向量。
    """

    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
    )

    dense: list[float] = Field(min_length=1)

    sparse: dict[int, float] = Field(
        default_factory=dict,
    )


class EmbeddingResult(BaseModel):
    """批量向量推理结果。"""

    model: ModelIdentity

    dimension: int = Field(gt=0)

    vectors: list[EmbeddingVector]

    elapsed_seconds: float = Field(ge=0)


class RerankCandidate(BaseModel):
    """待精排候选概念。"""

    candidate_id: str = Field(min_length=1)

    document: str = Field(min_length=1)


class RerankItem(BaseModel):
    """候选精排结果。

    score 是模型排序分数，
    不是经过校准的正确概率。
    """

    candidate_id: str

    score: float = Field(
        allow_inf_nan=False,
    )

    rank: int = Field(ge=1)


class RerankResult(BaseModel):
    """统一精排结果。"""

    model: ModelIdentity

    items: list[RerankItem]

    elapsed_seconds: float = Field(ge=0)


class EmbeddingProvider(Protocol):
    """向量模型标准接口。"""

    identity: ModelIdentity

    def encode(
        self,
        documents: list[str],
    ) -> EmbeddingResult:
        ...


class RerankerProvider(Protocol):
    """精排模型标准接口。"""

    identity: ModelIdentity

    def rerank(
        self,
        query: str,
        candidates: list[RerankCandidate],
        *,
        top_k: int = 10,
    ) -> RerankResult:
        ...


class ReasoningProvider(Protocol):
    """结构化推理模型接口。

    与现有 DeepSeekProvider 保持兼容。
    """

    def complete_json(
        self,
        system_prompt: str,
        payload: dict,
    ) -> dict:
        ...