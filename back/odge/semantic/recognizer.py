"""Independent semantic recognition contract."""
from typing import Protocol
from collections.abc import Mapping
from odge.profiling.models import FieldProfile
from .models import SemanticResult
from .type_system import SemanticType

class SemanticRecognizer(Protocol):
    def recognize(self, field: FieldProfile, *,
                  context: Mapping[SemanticType, float] | None = None) -> SemanticResult: ...
