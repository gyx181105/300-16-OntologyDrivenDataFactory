from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column
from infrastructure.database.base import BaseModel
from app.models.job_v2 import GovernanceJobV2

class GovernanceResultV2(BaseModel):
    __tablename__ = "governance_results_v2"
    job_id: Mapped[str] = mapped_column(ForeignKey("governance_jobs_v2.id"), unique=True)
    report_json: Mapped[str] = mapped_column(Text)
