"""Allowlisted operator metadata; unsupported operators fail closed."""
from types import MappingProxyType

OPERATORS = MappingProxyType({"NORMALIZE": "medium", "VALIDATE": "low"})

def operator_risk(name: str) -> str:
    if name not in OPERATORS:
        raise ValueError("Unsupported operator")
    return OPERATORS[name]
