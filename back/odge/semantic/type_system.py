"""USTS v0.1: extensible semantic definitions, separate from physical types."""
from dataclasses import dataclass
from enum import StrEnum

USTS_VERSION = "0.1.0"

class SemanticType(StrEnum):
    UNKNOWN = "unknown"
    IDENTIFIER = "identifier"
    PERSON_IDENTIFIER = "person_identifier"
    PERSON_NAME = "person_name"
    PHONE = "phone"
    EMAIL = "email"
    BIRTH_DATE = "birth_date"
    ADMISSION_TIME = "admission_time"
    DATE = "date"
    MEASUREMENT = "measurement"
    LAB_MEASUREMENT = "lab_measurement"
    AMOUNT = "amount"
    QUANTITY = "quantity"
    CATEGORY = "category"
    BOOLEAN = "boolean"

@dataclass(frozen=True)
class TypeDefinition:
    kind: SemanticType
    aliases: tuple[str, ...]
    physical_types: frozenset[str]
    patterns: tuple[str, ...] = ()

def definition(kind, aliases, physical, patterns=()):
    return TypeDefinition(kind, tuple(aliases.split("|")), frozenset(physical.split("|")), patterns)

T = SemanticType
DEFAULT_TYPES = (
    definition(T.IDENTIFIER, "id|code|编号|编码", "string|integer", ("uuid_shape", "leading_zero")),
    definition(T.PERSON_IDENTIFIER, "patient_id|pat_id|患者编号|患者id|person_id", "string|integer"),
    definition(T.PERSON_NAME, "name|person_name|patient_name|xm|姓名", "string"),
    definition(T.PHONE, "phone|mobile|telephone|手机号|联系电话", "string|integer", ("china_mobile_shape",)),
    definition(T.EMAIL, "email|邮箱|电子邮件", "string", ("email_shape",)),
    definition(T.BIRTH_DATE, "birth_date|birthday|csrq|出生日期", "date|datetime|string", ("iso_date_shape",)),
    definition(T.ADMISSION_TIME, "admission_time|admission_date|ryrq|入院时间|入院日期", "date|datetime|string", ("iso_date_shape",)),
    definition(T.DATE, "date|日期", "date|datetime|string", ("iso_date_shape",)),
    definition(T.MEASUREMENT, "measurement|value|测量值", "integer|decimal"),
    definition(T.LAB_MEASUREMENT, "afp|alt|ast|检验值|lab_value", "integer|decimal"),
    definition(T.AMOUNT, "amount|price|金额|价格", "integer|decimal"),
    definition(T.QUANTITY, "quantity|count|数量", "integer|decimal"),
    definition(T.CATEGORY, "category|status|类别|状态", "string|integer"),
    definition(T.BOOLEAN, "enabled|is_active|是否启用", "boolean"),
)
