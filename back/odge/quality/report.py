from dataclasses import dataclass
from odge.runtime.models import ExecutionResult

@dataclass(frozen=True)
class QualityReport:
    total_rows: int
    passed_rows: int
    rejected_rows: int
    pass_ratio: float | None
    rule_failures: tuple[tuple[str, int], ...]

def build_report(result: ExecutionResult) -> QualityReport:
    passed, rejected = result.processed.num_rows, result.quarantine.num_rows
    total = passed + rejected
    return QualityReport(total, passed, rejected, passed / total if total else None,
                         tuple((o.rule_id, len(o.failed_rows)) for o in result.outcomes))
