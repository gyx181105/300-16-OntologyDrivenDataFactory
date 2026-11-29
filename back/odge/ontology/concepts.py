"""Local versioned ontology contract, independent of KEE transport."""
from pydantic import BaseModel, Field, model_validator
from odge.semantic.type_system import SemanticType
from odge.profiling.models import PhysicalType

class Concept(BaseModel):
    concept_id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    aliases: tuple[str, ...] = ()
    semantic_type: SemanticType
    physical_types: frozenset[PhysicalType] = frozenset()
    unit: str | None = None

class OntologySnapshot(BaseModel):
    ontology_id: str = Field(min_length=1)
    version: str = Field(min_length=1)
    concepts: tuple[Concept, ...]

    @model_validator(mode="after")
    def unique_ids(self):
        if len({c.concept_id for c in self.concepts}) != len(self.concepts):
            raise ValueError("Duplicate concept ID")
        return self
