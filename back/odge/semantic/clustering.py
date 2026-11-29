"""Bounded lexical candidate grouping, avoiding all-pairs comparisons."""
from collections import defaultdict
from collections.abc import Iterable
from .encoder import normalize

def cluster_fields(fields: Iterable[tuple[int, str]]) -> list[tuple[int, ...]]:
    groups: dict[str, list[int]] = defaultdict(list)
    for ordinal, name in fields:
        key = normalize(name)
        if key:
            groups[key].append(ordinal)
    return sorted(tuple(sorted(ids)) for ids in groups.values() if len(ids) > 1)
