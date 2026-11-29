"""Versioned dataset snapshot metadata."""
from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint, BigInteger
from sqlalchemy.orm import Mapped, mapped_column
from infrastructure.database.base import SoftDeleteModel
from app.models.source import DataSource  # register parent table
from app.models.project import Project  # register parent table


class Dataset(SoftDeleteModel):
    __tablename__ = "datasets"
    __table_args__ = (
        UniqueConstraint("source_id", "code", "version"),
        CheckConstraint("version >= 1", name="positive_version"),
        CheckConstraint("row_count >= 0 AND field_count >= 0", name="nonnegative_counts"),
        CheckConstraint("length(content_hash) = 64", name="sha256_length"),
        CheckConstraint("length(trim(code)) > 0", name="nonempty_code"),
    )

    source_id: Mapped[str] = mapped_column(
        ForeignKey("data_sources.id", ondelete="RESTRICT"), index=True
    )
    code: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))
    version: Mapped[int] = mapped_column(default=1)
    snapshot_uri: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))
    row_count: Mapped[int] = mapped_column(BigInteger)
    field_count: Mapped[int] = mapped_column()
    parent_dataset_id: Mapped[str | None] = mapped_column(
        ForeignKey("datasets.id", ondelete="RESTRICT"), index=True
    )

    def __init__(self, **kwargs):
        kwargs.setdefault("version", 1)
        digest = kwargs.get("content_hash", "")
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("Expected lowercase SHA-256")
        for key in ("row_count", "field_count", "version"):
            value = kwargs.get(key)
            if type(value) is not int or value < (1 if key == "version" else 0):
                raise ValueError("Invalid dataset count or version")
        super().__init__(**kwargs)
