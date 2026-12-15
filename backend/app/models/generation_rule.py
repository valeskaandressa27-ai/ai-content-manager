from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models.mixins import TimestampMixin


class GenerationRule(TimestampMixin, Base):
    """Regra de geração agendada: gera um conteúdo e o envia para a fila de aprovação."""

    __tablename__ = "generation_rules"
    __table_args__ = (
        Index("ix_generation_rules_due", "active", "next_run_at"),
        Index("ix_generation_rules_user", "user_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    content_type: Mapped[str] = mapped_column(String(50), nullable=False)
    # Campos de ContentGenerateRequest (sem content_type): produto, público, tom etc.
    input_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    frequency: Mapped[str] = mapped_column(String(10), nullable=False)  # daily | weekly
    weekday: Mapped[int | None] = mapped_column(Integer)  # 0 = segunda ... 6 = domingo (só semanal)
    run_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=8)  # hora local (USAGE_TIMEZONE)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    next_run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_status: Mapped[str | None] = mapped_column(String(20))
