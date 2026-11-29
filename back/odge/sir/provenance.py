"""Evidence references without raw record values."""
from pydantic import BaseModel, Field, ConfigDict

class Provenance(BaseModel):
    model_config = ConfigDict(frozen=True)
    snapshot_id: str = Field(min_length=1)
    profile_ref: str = Field(min_length=1)
    ontology_id: str = Field(min_length=1)
    ontology_version: str = Field(min_length=1)
    algorithm_version: str = "alignment-0.1.0"
    type_system_version: str = Field(min_length=1)
