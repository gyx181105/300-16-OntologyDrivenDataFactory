"""GIR 2.0 类型化算子。禁止任意 SQL、Python 和表达式。"""
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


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


class Unique(OperatorBase):
    """字段唯一性：保留首次出现，重复行进入隔离。"""
    kind: Literal["UNIQUE"] = "UNIQUE"


class AcceptedValues(OperatorBase):
    """取值落在白名单内；不在名单中的非空值进入隔离。"""
    kind: Literal["ACCEPTED_VALUES"] = "ACCEPTED_VALUES"
    values: tuple[str, ...] = Field(min_length=1, max_length=64)

    @field_validator("values", mode="before")
    @classmethod
    def coerce_values(cls, value):
        if isinstance(value, list):
            return tuple(value)
        return value


class Mask(OperatorBase):
    kind: Literal["MASK"] = "MASK"
    mode: Literal["redact"] = "redact"


OperatorV2 = Annotated[
    Normalize | Cast | Validate | Unique | AcceptedValues | Mask,
    Field(discriminator="kind"),
]
