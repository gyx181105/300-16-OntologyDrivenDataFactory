"""Sample statistics; never return raw distinct values."""
import math
from statistics import fmean
from .models import FieldStatistics, PhysicalType
from .type_inference import is_missing

def summarize(values: list[object], kind: PhysicalType) -> FieldStatistics:
    present = [v for v in values if not is_missing(v)]
    count = len(values)
    lengths = [len(str(v)) for v in present]
    mean = None
    if present and kind in {"integer", "decimal"}:
        try:
            nums = [float(v) for v in present]
            if all(math.isfinite(v) for v in nums):
                candidate = fmean(nums)
                if math.isfinite(candidate):
                    mean = candidate
        except (ValueError, TypeError, OverflowError):
            pass
    return FieldStatistics(
        sample_count=count, null_count=count-len(present),
        distinct_count=len({(type(v).__name__, str(v)) for v in present}),
        null_ratio=(count-len(present))/count if count else 0.0,
        min_length=min(lengths, default=None), max_length=max(lengths, default=None),
        numeric_mean=mean,
    )
