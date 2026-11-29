from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column
from infrastructure.database.base import BaseModel
from app.models.job import GovernanceJob

class ReviewRecord(BaseModel):
    __tablename__ = "review_records"
    job_id: Mapped[str] = mapped_column(ForeignKey("governance_jobs.id"), unique=True)
    approval_json: Mapped[str] = mapped_column(Text)
