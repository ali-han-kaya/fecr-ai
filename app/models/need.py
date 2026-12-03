import uuid
from datetime import datetime
from sqlalchemy import Text, Boolean, Integer, Numeric, DateTime, func, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
from ..db import Base
from .enums import NeedStatus, SourceType


class Need(Base):
    __tablename__ = "needs"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unit: Mapped[str | None] = mapped_column(Text, nullable=True)
    cost_estimate: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_type: Mapped[SourceType] = mapped_column(
        SAEnum(SourceType, name="source_type", native_enum=True, values_callable=lambda x: [e.value for e in x]),
        nullable=False, default=SourceType.organization_provided, server_default="organization_provided"
    )
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    source_snapshot_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("source_snapshots.id"), nullable=True)
    requester_ref: Mapped[str] = mapped_column(Text, nullable=False)  # PII validasyonu schema katmanında (D4)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default='false')
    status: Mapped[NeedStatus] = mapped_column(
        SAEnum(NeedStatus, name="need_status", native_enum=True, values_callable=lambda x: [e.value for e in x]),
        nullable=False, default=NeedStatus.SUBMITTED, server_default="SUBMITTED"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
