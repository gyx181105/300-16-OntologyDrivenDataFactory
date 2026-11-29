"""Stable SIR identifiers and mapping lifecycle."""
from enum import StrEnum

SIR_VERSION = "0.1.0"

class MappingStatus(StrEnum):
    UNMAPPED = "unmapped"
    PROPOSED = "proposed"
    AMBIGUOUS = "ambiguous"
