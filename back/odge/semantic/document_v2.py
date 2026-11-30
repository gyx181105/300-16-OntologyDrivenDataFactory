"""仅使用字段元数据构建语义文档，不包含原始样本。"""
from pydantic import BaseModel, ConfigDict, Field
from odge.semantic.type_system import SemanticType
from odge.profiling.models import PhysicalType

class FieldDocument(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    field_id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=256)
    table_name: str = Field(default="", max_length=256)
    physical_type: PhysicalType
    initial_semantic: SemanticType
    neighbors: tuple[str, ...] = Field(default=(), max_length=20)

    def render(self) -> str:
        return f"field={self.name}; table={self.table_name}; physical={self.physical_type}; neighbors={', '.join(x[:256] for x in self.neighbors)}"
