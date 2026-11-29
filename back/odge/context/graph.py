"""Sparse field context graph, scoped to one dataset profile."""
from typing import Literal
from pydantic import BaseModel, Field

class FieldNode(BaseModel):
    ordinal: int
    name: str
    physical_type: str

class FieldEdge(BaseModel):
    source: int
    target: int
    relation: Literal["adjacent", "same_normalized_name"]
    weight: float = Field(ge=0, le=1)

class FieldContextGraph(BaseModel):
    nodes: list[FieldNode]
    edges: list[FieldEdge]
