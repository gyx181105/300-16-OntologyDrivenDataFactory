"""Group unresolved fields by exact normalized metadata, not raw values."""
from collections import defaultdict
from odge.sir.models import SemanticField
from odge.sir.types import MappingStatus
from odge.semantic.encoder import normalize

def discover(fields: list[SemanticField]) -> dict[tuple[str, str], tuple[str, ...]]:
    groups = defaultdict(set)
    for f in fields:
        if f.status != MappingStatus.PROPOSED and normalize(f.physical_name):
            groups[(normalize(f.physical_name), f.physical_type)].add(f.field_id)
    return {key: tuple(sorted(ids)) for key, ids in sorted(groups.items())}
