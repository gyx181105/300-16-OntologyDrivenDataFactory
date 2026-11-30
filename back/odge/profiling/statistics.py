"""Sample statistics; never return raw distinct values."""
import math
from statistics import fmean
from .models import FieldStatistics, PhysicalType
from .type_inference import is_missing, classify
from collections import Counter

def summarize(values: list[object], kind: PhysicalType) -> FieldStatistics:
    present = [v for v in values if not is_missing(v)]
    count = len(values)
    lengths = [len(str(v)) for v in present]
    shapes = Counter(classify(v) for v in present)
    observed = len(present)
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
        mean_length=fmean(lengths) if lengths else None,
        fixed_length=min(lengths)==max(lengths) if lengths else None,
        integer_shape_ratio=shapes['integer']/observed if observed else None,
        decimal_shape_ratio=shapes['decimal']/observed if observed else None,
        valid_temporal_ratio=(shapes['date']+shapes['datetime'])/observed if observed else None,
    )
