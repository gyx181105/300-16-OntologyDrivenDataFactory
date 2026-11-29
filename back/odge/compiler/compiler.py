from typing import Protocol
from odge.governance_ir.plan import GovernancePlan
from .models import CompiledPlan

class Compiler(Protocol):
    def compile(self, plan: GovernancePlan, schema: dict[str, str]) -> CompiledPlan: ...
