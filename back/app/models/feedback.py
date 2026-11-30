from sqlalchemy import String, Text, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from infrastructure.database.base import BaseModel

class MappingFeedback(BaseModel):
    __tablename__ = "mapping_feedback"
    project_id: Mapped[str] = mapped_column(String(64), index=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"), index=True)
    field_id: Mapped[str] = mapped_column(String(64))
    payload: Mapped[str] = mapped_column(Text)
