"""GIR 2.0 类型化算子。禁止任意 SQL、Python 和表达式。"""
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field

class OperatorBase(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    field_id: str = Field(min_length=1)

class Normalize(OperatorBase):
    kind: Literal["NORMALIZE"] = "NORMALIZE"
    mode: Literal["trim", "lower", "upper"] = "trim"

class Cast(OperatorBase):
    kind: Literal["CAST"] = "CAST"
    target: Literal["string", "integer", "decimal", "date"]
    on_error: Literal["quarantine"] = "quarantine"

class Validate(OperatorBase):
    kind: Literal["VALIDATE"] = "VALIDATE"
    check: Literal["not_null", "non_blank"]

class Mask(OperatorBase):
    kind: Literal["MASK"] = "MASK"
    mode: Literal["redact"] = "redact"

OperatorV2 = Annotated[Normalize | Cast | Validate | Mask, Field(discriminator="kind")]
