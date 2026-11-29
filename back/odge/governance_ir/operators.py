"""Closed, typed operator vocabulary for the first runtime."""
from typing import Literal, Annotated
from pydantic import BaseModel, ConfigDict, Field

class OperatorBase(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    field: str = Field(min_length=1)

class Normalize(OperatorBase):
    op: Literal["NORMALIZE"] = "NORMALIZE"
    mode: Literal["trim"] = "trim"

class Validate(OperatorBase):
    op: Literal["VALIDATE"] = "VALIDATE"
    check: Literal["not_null", "non_blank"]

Operator = Annotated[Normalize | Validate, Field(discriminator="op")]
