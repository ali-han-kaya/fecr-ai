import uuid
from datetime import datetime
from sqlalchemy import DateTime, func, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID, JSONB
from ..db import Base
from .enums import ActionType


class ImpactEvent(Base):
    """D6: action_type enum. source_verification_id human_reviews.id FK (invariant 10)."""
    __tablename__ = "impact_events"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    need_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("needs.id"), nullable=False)
    action_type: Mapped[ActionType] = mapped_column(
        SAEnum(ActionType, name="action_type", native_enum=True, values_callable=lambda x: [e.value for e in x]),
        nullable=False
    )
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    source_verification_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("human_reviews.id"), nullable=False
    )
    # SQL kolon adı 'metadata' (spec uyumu), Python attribute 'event_metadata' (Base.metadata çakışmasını önle)
    event_metadata: Mapped[dict | None] = mapped_column("metadata", JSONB, nullable=True)
