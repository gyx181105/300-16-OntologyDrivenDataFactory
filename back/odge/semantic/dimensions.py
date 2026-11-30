"""USTS 多维描述：保留旧类型契约，不将物理形态当作业务角色。"""
from enum import StrEnum
from pydantic import BaseModel, ConfigDict, Field
from odge.profiling.models import FieldProfile, PhysicalType
from .type_system import SemanticType as T

DIMENSIONS_VERSION = "1.0.0"

class SemanticFamily(StrEnum):
    UNKNOWN = "unknown"
    IDENTIFIER = "identifier"
    NAME = "name"
    CONTACT = "contact"
    TEMPORAL = "temporal"
    MEASUREMENT = "measurement"
    CATEGORY = "category"
    BOOLEAN = "boolean"

_FAMILIES = {
    T.UNKNOWN: SemanticFamily.UNKNOWN,
    T.IDENTIFIER: SemanticFamily.IDENTIFIER,
    T.PERSON_IDENTIFIER: SemanticFamily.IDENTIFIER,
    T.PERSON_NAME: SemanticFamily.NAME,
    T.PHONE: SemanticFamily.CONTACT,
    T.EMAIL: SemanticFamily.CONTACT,
    T.DATE: SemanticFamily.TEMPORAL,
    T.BIRTH_DATE: SemanticFamily.TEMPORAL,
    T.ADMISSION_TIME: SemanticFamily.TEMPORAL,
    T.MEASUREMENT: SemanticFamily.MEASUREMENT,
    T.LAB_MEASUREMENT: SemanticFamily.MEASUREMENT,
    T.AMOUNT: SemanticFamily.MEASUREMENT,
    T.QUANTITY: SemanticFamily.MEASUREMENT,
    T.CATEGORY: SemanticFamily.CATEGORY,
    T.BOOLEAN: SemanticFamily.BOOLEAN,
}
_ROLES = {T.PERSON_IDENTIFIER,T.PERSON_NAME,T.BIRTH_DATE,T.ADMISSION_TIME,
          T.LAB_MEASUREMENT,T.AMOUNT,T.QUANTITY,T.PHONE,T.EMAIL}

class SemanticAttributes(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    null_ratio: float = Field(ge=0,le=1)
    distinct_ratio: float | None = Field(default=None,ge=0,le=1)
    patterns: dict[str,float] = Field(default_factory=dict)

class SemanticDescriptor(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    schema_version: str = DIMENSIONS_VERSION
    physical_type: PhysicalType
    family: SemanticFamily
    legacy_type: T
    business_role: T | None = None
    attributes: SemanticAttributes
    review_required: bool = True

def describe(field: FieldProfile, kind: T) -> SemanticDescriptor:
    """仅投影已识别类型；不新增业务角色推断，不绑定本体。"""
    stats=field.statistics
    observed=stats.sample_count-stats.null_count
    return SemanticDescriptor(
        physical_type=field.inferred_type,family=_FAMILIES[kind],
        legacy_type=kind,business_role=kind if kind in _ROLES else None,
        attributes=SemanticAttributes(null_ratio=stats.null_ratio,
            distinct_ratio=min(1.0,stats.distinct_count/observed) if observed>0 else None,
            patterns=dict(field.patterns)))
