"""版本化治理策略：与本体概念关联，不允许任意表达式。"""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

class ConceptPolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    concept_id: str = Field(min_length=1)
    normalize: Literal["trim","lower","upper"] | None = None
    cast: Literal["string","integer","decimal","date"] | None = None
    required: bool = False
    redact: bool = False

    @model_validator(mode="after")
    def nonempty(self):
        if not (self.normalize or self.cast or self.required or self.redact):
            raise ValueError("Empty concept policy")
        return self

class PolicySnapshot(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    ontology_id: str = Field(min_length=1)
    ontology_version: str = Field(min_length=1)
    policy_version: str = Field(min_length=1)
    policies: tuple[ConceptPolicy,...]

    @model_validator(mode="after")
    def unique(self):
        if len({p.concept_id for p in self.policies}) != len(self.policies):
            raise ValueError("Duplicate concept policy")
        return self
