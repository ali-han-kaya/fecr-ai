"""D8: Idempotency-Key cache.

Aynı (key, endpoint) çifti için varsayılan 24 saat (`IDEMPOTENCY_TTL_HOURS`) içinde aynı
response döner.
TTL süresi geçmiş kayıtlar arka planda temizlenir (v0.2'de cron; v0.1'de
sorgu anında kontrol).
"""
from datetime import datetime
from sqlalchemy import Text, DateTime, Integer, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB
from ..db import Base


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    endpoint: Mapped[str] = mapped_column(Text, nullable=False)
    response_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
