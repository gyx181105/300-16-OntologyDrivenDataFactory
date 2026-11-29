"""In-memory transaction checkpoint; no durable resume yet."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Checkpoint:
    input_hash: str
    plan_hash: str
    completed_rules: int = 0
