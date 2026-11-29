"""Pattern evidence, not validated identity or semantic labels."""
import re
from .type_inference import is_missing

PATTERNS = {
    "digits": re.compile(r"[0-9]+"),
    "leading_zero": re.compile(r"0[0-9]+"),
    "iso_date_shape": re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}"),
    "email_shape": re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+"),
    "uuid_shape": re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"),
    "china_mobile_shape": re.compile(r"1[3-9][0-9]{9}"),
    "china_id_shape": re.compile(r"[0-9]{17}[0-9Xx]"),
}

def detect_patterns(values: list[object]) -> dict[str, float]:
    present = [str(v).strip() for v in values if not is_missing(v)]
    if not present:
        return {}
    result = {}
    for name, pattern in PATTERNS.items():
        count = sum(pattern.fullmatch(v) is not None for v in present)
        if count:
            result[name] = count / len(present)
    return result
