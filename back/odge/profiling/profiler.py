"""Bounded deterministic prefix sampling, independent of connectors and ORM."""
from collections.abc import Iterable, Sequence
from .models import DatasetProfile, FieldProfile
from .type_inference import infer_type
from .statistics import summarize
from .pattern_detection import detect_patterns

def profile_fields(
    fields: Sequence[str], rows: Iterable[Sequence[object]], *,
    sample_size: int = 10000, max_cells: int = 2_000_000,
) -> DatasetProfile:
    if not fields or len(set(fields)) != len(fields) or any(not f.strip() for f in fields):
        raise ValueError("Invalid field names")
    if sample_size <= 0 or max_cells < len(fields):
        raise ValueError("Invalid sampling budget")
    limit = min(sample_size, max_cells // len(fields))
    columns: list[list[object]] = [[] for _ in fields]
    count = 0
    truncated = False
    for row in rows:
        if count == limit:
            truncated = True
            break
        if len(row) != len(fields):
            raise ValueError("Row width mismatch")
        for column, value in zip(columns, row, strict=True):
            column.append(value)
        count += 1
    profiles = []
    for ordinal, (name, values) in enumerate(zip(fields, columns, strict=True)):
        kind, confidence = infer_type(values)
        profiles.append(FieldProfile(
            ordinal=ordinal, name=name, inferred_type=kind,
            type_confidence=confidence, statistics=summarize(values, kind),
            patterns=detect_patterns(values),
        ))
    return DatasetProfile(sampled_rows=count, truncated=truncated, fields=profiles)
