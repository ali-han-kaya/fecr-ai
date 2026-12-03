import uuid
from datetime import datetime
from sqlalchemy import Text, DateTime, func, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID, JSONB
from ..db import Base
from .enums import CheckType, CheckStatus, Decision


class VerificationCheck(Base):
    """D6: check_type ve status enum."""
    __tablename__ = "verification_checks"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    need_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("needs.id"), nullable=False)
    check_type: Mapped[CheckType] = mapped_column(
        SAEnum(CheckType, name="check_type", native_enum=True, values_callable=lambda x: [e.value for e in x]),
        nullable=False
    )
    status: Mapped[CheckStatus] = mapped_column(
        SAEnum(CheckStatus, name="check_status", native_enum=True, values_callable=lambda x: [e.value for e in x]),
        nullable=False, default=CheckStatus.pending, server_default="pending"
    )
    details: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    performed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    performed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class HumanReview(Base):
    """D6: decision enum. reviewer_id DB'de reviewers tablosuna karşılık gelmeli (D1)."""
    __tablename__ = "human_reviews"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    need_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("needs.id"), nullable=False)
    reviewer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    decision: Mapped[Decision] = mapped_column(
        SAEnum(Decision, name="decision_type", native_enum=True, values_callable=lambda x: [e.value for e in x]),
        nullable=False
    )
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
