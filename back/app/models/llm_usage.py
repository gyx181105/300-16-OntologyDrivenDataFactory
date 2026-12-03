from sqlalchemy import Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from infrastructure.database.base import BaseModel


class LlmUsageEvent(BaseModel):
    """一次大模型 HTTP 调用的 token 消耗记录。"""

    __tablename__ = "llm_usage_events"

    provider: Mapped[str] = mapped_column(String(64), index=True)
    slot: Mapped[str] = mapped_column(String(64), index=True)
    model: Mapped[str] = mapped_column(String(128), index=True)
    endpoint: Mapped[str] = mapped_column(String(64))
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    elapsed_ms: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(32), default="ok")
