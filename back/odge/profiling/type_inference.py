"""Conservative physical type inference; not semantic classification."""
import re
from datetime import date, datetime
from decimal import Decimal
from collections import Counter
from .models import PhysicalType

def is_missing(value: object) -> bool:
    return value is None or isinstance(value, str) and not value.strip()

def classify(value: object) -> PhysicalType:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, datetime):
        return "datetime"
    if isinstance(value, date):
        return "date"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, (float, Decimal)):
        return "decimal"
    text = str(value).strip()
    if text.lower() in {"true", "false"}:
        return "boolean"
    if re.fullmatch(r"[+-]?(0|[1-9][0-9]*)", text):
        return "integer"
    if re.fullmatch(r"[+-]?(0|[1-9][0-9]*)\.[0-9]+", text):
        return "decimal"
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            date.fromisoformat(text)
            return "date"
        if re.match(r"^\d{4}-\d{2}-\d{2}[T ]", text):
            datetime.fromisoformat(text)
            return "datetime"
    except ValueError:
        pass
    return "string"

def infer_type(values: list[object]) -> tuple[PhysicalType, float]:
    counts = Counter(classify(v) for v in values if not is_missing(v))
    total = sum(counts.values())
    if not total:
        return "unknown", 0.0
    if counts.keys() <= {"integer", "decimal"}:
        return ("decimal" if counts["decimal"] else "integer"), 1.0
    kind, count = counts.most_common(1)[0]
    if count == total:
        return kind, 1.0
    return "string", counts["string"] / total
