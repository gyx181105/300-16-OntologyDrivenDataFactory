"""Union of failed row IDs across validation rules."""
from odge.runtime.models import RuleOutcome

def rejected_rows(outcomes: tuple[RuleOutcome, ...], row_count: int) -> tuple[int, ...]:
    ids = {i for outcome in outcomes for i in outcome.failed_rows}
    if any(i < 0 or i >= row_count for i in ids):
        raise ValueError("Invalid rejected row index")
    return tuple(sorted(ids))
