from dataclasses import dataclass

@dataclass(frozen=True)
class CompiledRule:
    rule_id: str
    sql: str
    validation: bool

@dataclass(frozen=True)
class CompiledPlan:
    plan_hash: str
    rules: tuple[CompiledRule, ...]
