
"""Project-scoped reviewed mapping memory."""

from dataclasses import dataclass
from math import log1p

from odge.evolution.reviewed_memory import (
    build_memory,
    normalize,
)


@dataclass(frozen=True)
class MemoryEvidence:
    concept_id: str
    score: float
    support: int
    feedback_ids: tuple[str, ...]


class MappingMemoryMatcher:

    def __init__(
        self,
        records,
        project_id,
        snapshot,
        *,
        exclude_snapshot_id=None,
    ):
        records = [
            record
            for record in records
            if record.snapshot_id != exclude_snapshot_id
        ]

        self.project_id = project_id
        self.ontology_id = snapshot.ontology_id
        self.ontology_version = snapshot.version

        self.memory = build_memory(
            records,
            project_id,
            snapshot,
        )

    def lookup(
        self,
        field_name: str,
        physical_type: str,
    ) -> MemoryEvidence | None:

        key = (
            normalize(field_name),
            physical_type,
        )

        record = self.memory.get(key)

        if record is None:
            return None

        support = record["support"]

        if support < 1:
            return None

        # Heuristic evidence score, not probability.
        score = min(
            0.98,
            0.75 + 0.08 * log1p(support),
        )

        return MemoryEvidence(
            concept_id=record["concept_id"],
            score=score,
            support=support,
            feedback_ids=tuple(
                record["feedback_ids"]
            ),
        )

    def __len__(self):
        return len(self.memory)
