from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from infrastructure.database.base import BaseModel
from app.models.dataset import Dataset

class GovernanceJob(BaseModel):
    __tablename__ = "governance_jobs"
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"), index=True)
    status: Mapped[str] = mapped_column(String(32), default="review_required")
    plan_json: Mapped[str] = mapped_column(Text)
    schema_json: Mapped[str] = mapped_column(Text)
    input_hash: Mapped[str] = mapped_column(String(64))
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
