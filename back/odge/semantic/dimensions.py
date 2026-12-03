"""Optional multi-dimensional field descriptors for historical SemanticResult payloads."""
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from odge.profiling.models import FieldProfile, PhysicalType

from .type_system import SemanticType as T

DIMENSIONS_VERSION = "1.1.0"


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
_ROLES = {
    T.PERSON_IDENTIFIER, T.PERSON_NAME, T.BIRTH_DATE, T.ADMISSION_TIME,
    T.LAB_MEASUREMENT, T.AMOUNT, T.QUANTITY, T.PHONE, T.EMAIL,
}


class SemanticAttributes(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    null_ratio: float = Field(ge=0, le=1)
    distinct_ratio: float | None = Field(default=None, ge=0, le=1)
    sample_count: int | None = Field(default=None, ge=0)
    non_null_count: int | None = Field(default=None, ge=0)
    type_confidence: float | None = Field(default=None, ge=0, le=1)
    min_length: int | None = None
    max_length: int | None = None
    mean_length: float | None = None
    fixed_length: bool | None = None
    integer_shape_ratio: float | None = None
    decimal_shape_ratio: float | None = None
    valid_temporal_ratio: float | None = None
    patterns: dict[str, float] = Field(default_factory=dict)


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
    """Project profile statistics onto a descriptor; no business-role inference."""
    stats = field.statistics
    observed = stats.sample_count - stats.null_count
    return SemanticDescriptor(
        physical_type=field.inferred_type,
        family=_FAMILIES[kind],
        legacy_type=kind,
        business_role=kind if kind in _ROLES else None,
        attributes=SemanticAttributes(
            null_ratio=stats.null_ratio,
            distinct_ratio=min(1.0, stats.distinct_count / observed) if observed > 0 else None,
            sample_count=stats.sample_count,
            non_null_count=max(0, observed),
            type_confidence=field.type_confidence,
            min_length=stats.min_length,
            max_length=stats.max_length,
            mean_length=stats.mean_length,
            fixed_length=stats.fixed_length,
            integer_shape_ratio=stats.integer_shape_ratio,
            decimal_shape_ratio=stats.decimal_shape_ratio,
            valid_temporal_ratio=stats.valid_temporal_ratio,
            patterns=dict(field.patterns),
        ),
    )
