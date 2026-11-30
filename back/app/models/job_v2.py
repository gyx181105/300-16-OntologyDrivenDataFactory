from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from infrastructure.database.base import BaseModel
from app.models.dataset import Dataset

class GovernanceJobV2(BaseModel):
    __tablename__ = "governance_jobs_v2"
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"), index=True)
    creator_id: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32), default="review_required")
    policy_json: Mapped[str] = mapped_column(Text)
    execution_hash: Mapped[str] = mapped_column(String(64))
    preview_json: Mapped[str] = mapped_column(Text)
    approval_json: Mapped[str | None] = mapped_column(Text, nullable=True)
