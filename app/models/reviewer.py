"""D1: Reviewer allow-list. X-Reviewer-Id header'ı bu tabloda doğrulanır.

Reviewer kayıtları admin tarafından oluşturulur. Aktif olmayan reviewer'lar review
yapamaz (401). Tüm reviewer aksiyonları audit_logs'a yazılır.
"""
import uuid
from datetime import datetime
from sqlalchemy import Text, Boolean, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
from ..db import Base


class Reviewer(Base):
    __tablename__ = "reviewers"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default='true')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
