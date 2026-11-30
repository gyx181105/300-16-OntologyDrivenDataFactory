from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from infrastructure.database.base import BaseModel
from app.models.result_v2 import GovernanceResultV2

class DataAssetV2(BaseModel):
    __tablename__ = "data_assets_v2"
    job_id: Mapped[str] = mapped_column(ForeignKey("governance_jobs_v2.id"), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    publisher_id: Mapped[str] = mapped_column(String(128))
    manifest_json: Mapped[str] = mapped_column(Text)
