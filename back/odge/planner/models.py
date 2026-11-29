"""Explicit governance policy; no inferred destructive transformations."""
from pydantic import BaseModel, ConfigDict

class FieldPolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    trim: bool = False
    required: bool = False
