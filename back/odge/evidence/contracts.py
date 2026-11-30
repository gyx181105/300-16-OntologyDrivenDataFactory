"""HEAE 统一证据协议。分数是启发式支持度，不是概率。"""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class Evidence(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    concept_id: str = Field(min_length=1)
    channel: Literal["lexical", "dense", "reranker", "profile", "context", "memory", "semantic_llm", "expert_llm"]
    support: float = Field(ge=0, le=1, allow_inf_nan=False)
    source: str = Field(min_length=1)
    polarity: Literal["support", "oppose"] = "support"

class Candidate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    concept_id: str
    evidence: tuple[Evidence, ...] = ()
    violations: tuple[str, ...] = ()

class Decision(BaseModel):
    model_config = ConfigDict(frozen=True)
    status: Literal["proposed", "ambiguous", "unmapped"]
    concept_id: str | None = None
    scores: dict[str, float] = Field(default_factory=dict)
    reason: str
    review_required: Literal[True] = True
