import uuid
from datetime import datetime
from sqlalchemy import Text, Boolean, Date, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
from ..db import Base


class SourceSnapshot(Base):
    """D2 hibrit: snapshot hem auto-fetched hem manual olabilir.

    fetch_status: 'auto_fetched' | 'manual' | 'auto_failed'
    """
    __tablename__ = "source_snapshots"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)
    raw_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    fetch_status: Mapped[str] = mapped_column(Text, nullable=False, server_default='manual')
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fetch_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class Organization(Base):
    """D3: is_partner metadata.

    is_partner: yalnızca admin PATCH ile true olur (POST'ta her zaman false).
    partnership_doc_url: is_partner=true için zorunlu (uygulama katmanı kontrol eder).
    partner_since: ortaklık başlangıç tarihi.
    partner_added_by: işlemi yapan admin kullanıcı (audit için).
    """
    __tablename__ = "organizations"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    is_partner: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default='false')
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    source_snapshot_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    partnership_doc_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    partner_since: Mapped[Date | None] = mapped_column(Date, nullable=True)
    partner_added_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
