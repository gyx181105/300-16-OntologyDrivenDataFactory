from dataclasses import dataclass
import pyarrow as pa

@dataclass(frozen=True)
class RuleOutcome:
    rule_id: str
    failed_rows: tuple[int, ...]

@dataclass(frozen=True)
class ExecutionResult:
    processed: pa.Table
    quarantine: pa.Table
    outcomes: tuple[RuleOutcome, ...]
    plan_hash: str
    input_hash: str
    output_hash: str
