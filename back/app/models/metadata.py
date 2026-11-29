"""Physical field metadata, independent of inferred semantic meaning."""
from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from infrastructure.database.base import BaseModel
from app.models.dataset import Dataset  # register parent table


class FieldMetadata(BaseModel):
    __tablename__ = "field_metadata"
    __table_args__ = (
        UniqueConstraint("dataset_id", "ordinal"),
        CheckConstraint("ordinal >= 0", name="nonnegative_ordinal"),
    )

    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("datasets.id", ondelete="RESTRICT"), index=True
    )
    ordinal: Mapped[int] = mapped_column()
    physical_name: Mapped[str] = mapped_column(Text)
    physical_type: Mapped[str] = mapped_column(String(64), default="unknown")
    description: Mapped[str | None] = mapped_column(Text)
    nullable: Mapped[bool | None] = mapped_column()
