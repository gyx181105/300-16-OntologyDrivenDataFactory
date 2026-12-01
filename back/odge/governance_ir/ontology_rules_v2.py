"""版本化治理策略：与本体概念关联，不允许任意表达式。"""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ConceptPolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    concept_id: str = Field(min_length=1)
    normalize: Literal["trim", "lower", "upper"] | None = None
    cast: Literal["string", "integer", "decimal", "date"] | None = None
    required: bool = False
    # 仅对这些 field_id 做必填；None 且 required=True 时表示该概念下全部字段。
    required_fields: tuple[str, ...] | None = Field(default=None, max_length=128)
    unique: bool = False
    # 仅对这些 field_id 做 UNIQUE；None 且 unique=True 时表示该概念下全部字段（兼容旧行为）。
    unique_fields: tuple[str, ...] | None = Field(default=None, max_length=128)
    # 若设置，该概念策略只作用于这些字段（去空格等也不会落到同概念其他列）。
    active_fields: tuple[str, ...] | None = Field(default=None, max_length=128)
    accepted_values: tuple[str, ...] | None = Field(default=None, max_length=64)
    redact: bool = False

    @field_validator(
        "accepted_values",
        "unique_fields",
        "required_fields",
        "active_fields",
        mode="before",
    )
    @classmethod
    def coerce_str_tuples(cls, value):
        if isinstance(value, list):
            return tuple(value)
        return value

    @model_validator(mode="after")
    def nonempty(self):
        if not (
            self.normalize
            or self.cast
            or self.required
            or self.unique
            or self.accepted_values
            or self.redact
        ):
            raise ValueError("Empty concept policy")
        if self.accepted_values is not None:
            if not self.accepted_values:
                raise ValueError("accepted_values cannot be empty")
            if any(len(v) > 128 for v in self.accepted_values):
                raise ValueError("accepted_values entry too long")
        for label, values in (
            ("unique_fields", self.unique_fields),
            ("required_fields", self.required_fields),
            ("active_fields", self.active_fields),
        ):
            if values is None:
                continue
            if any(not f or len(f) > 64 for f in values):
                raise ValueError(f"Invalid {label} entry")
            if len(set(values)) != len(values):
                raise ValueError(f"Duplicate {label}")
        return self


class PolicySnapshot(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    ontology_id: str = Field(min_length=1)
    ontology_version: str = Field(min_length=1)
    policy_version: str = Field(min_length=1)
    policies: tuple[ConceptPolicy, ...]

    @model_validator(mode="after")
    def unique(self):
        if len({p.concept_id for p in self.policies}) != len(self.policies):
            raise ValueError("Duplicate concept policy")
        return self
