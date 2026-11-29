"""Serializable field profiles; no raw sample values."""
from typing import Literal
from pydantic import BaseModel, Field

PhysicalType = Literal["unknown", "boolean", "integer", "decimal", "date", "datetime", "string"]

class FieldStatistics(BaseModel):
    sample_count: int = Field(ge=0)
    null_count: int = Field(ge=0)
    distinct_count: int = Field(ge=0)
    null_ratio: float = Field(ge=0, le=1)
    min_length: int | None = None
    max_length: int | None = None
    numeric_mean: float | None = None

class FieldProfile(BaseModel):
    ordinal: int = Field(ge=0)
    name: str
    inferred_type: PhysicalType
    type_confidence: float = Field(ge=0, le=1)
    statistics: FieldStatistics
    patterns: dict[str, float] = Field(default_factory=dict)

class DatasetProfile(BaseModel):
    sampled_rows: int = Field(ge=0)
    truncated: bool
    fields: list[FieldProfile]
