"""Stable semantic type vocabulary for ontology concepts and historical SIR.

Business field meaning is produced by the LLM ontology builder, not by a fixed
rule dictionary. This enum remains as a compatibility vocabulary for stored
ontology snapshots and SIR records.
"""
from enum import StrEnum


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
