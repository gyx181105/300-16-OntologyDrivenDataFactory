"""固定白名单算子注册中心；不加载外部代码。"""
from dataclasses import dataclass
from types import MappingProxyType
from .operators_v2 import Normalize, Cast, Validate, Unique, AcceptedValues, Mask


@dataclass(frozen=True)
class OperatorSpec:
    schema: type
    mutates: bool
    category: str


REGISTRY = MappingProxyType({
    "NORMALIZE": OperatorSpec(Normalize, True, "standardization"),
    "CAST": OperatorSpec(Cast, True, "conversion"),
    "VALIDATE": OperatorSpec(Validate, False, "quality"),
    "UNIQUE": OperatorSpec(Unique, False, "quality"),
    "ACCEPTED_VALUES": OperatorSpec(AcceptedValues, False, "quality"),
    "MASK": OperatorSpec(Mask, True, "privacy"),
})


def output_type(operator, input_type: str) -> str:
    spec = REGISTRY.get(operator.kind)
    if spec is None or type(operator) is not spec.schema:
        raise ValueError("Unregistered operator")
    if input_type not in {
        "string",
        "integer",
        "decimal",
        "date",
        "datetime",
        "boolean",
        "float",
        "unknown",
    }:
        raise ValueError("Unsupported input type")
    if operator.kind in ("NORMALIZE", "MASK") or (
        operator.kind == "VALIDATE" and operator.check == "non_blank"
    ):
        if input_type != "string":
            raise ValueError("Operator requires string")
    if operator.kind == "CAST":
        return operator.target
    return input_type
