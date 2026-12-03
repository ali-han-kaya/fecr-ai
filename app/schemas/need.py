"""D4: PII validasyonu düzeltilmiş Need şemaları.

3 net pattern (utils/pii.py):
1. E-posta
2. Alman telefonu
3. İsim (titled + simple)

PII tespit edilirse ValueError fırlatır — hedef 422; v0.1'de serileştirme 500 üretir (spec §14.2).
"""
from pydantic import BaseModel, Field, field_validator, HttpUrl
from uuid import UUID
from datetime import datetime
from typing import Optional, Literal
from ..utils.pii import contains_pii


class NeedCreate(BaseModel):
    organization_id: UUID
    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=10, max_length=5000)
    quantity: Optional[int] = Field(None, ge=1, le=1_000_000)
    unit: Optional[str] = Field(None, max_length=50)
    cost_estimate: Optional[float] = Field(None, ge=0, le=1_000_000)
    currency: Optional[str] = Field("EUR", max_length=3)
    source_type: str = "organization_provided"
    source_url: HttpUrl
    source_snapshot_id: Optional[UUID] = None
    requester_ref: str = Field(..., min_length=3, max_length=120, description="Kurum içi ref, PII içermez (D4)")
    is_demo: bool = False

    @field_validator("requester_ref")
    @classmethod
    def no_pii(cls, v: str) -> str:
        """D4: 3 pattern'den biri eşleşirse PII var → ValueError; hedef 422, v0.1'de 500 (spec §14.2)."""
        if not v:
            return v
        is_pii, pattern = contains_pii(v)
        if is_pii:
            raise ValueError(
                f"requester_ref PII içeremez (pattern: {pattern}). "
                "Sadece kısa kurum içi kod kullanın (örn: BER-TAFEL-REQ-184)."
            )
        return v

    @field_validator("source_url")
    @classmethod
    def source_url_must_be_http(cls, v) -> str:
        # HttpUrl zaten http/https doğrular — burada ek kontrol yok
        return str(v)


class NeedOut(BaseModel):
    id: UUID
    organization_id: UUID
    title: str
    description: str
    quantity: Optional[int]
    unit: Optional[str]
    cost_estimate: Optional[float]
    currency: Optional[str]
    source_type: str
    source_url: str
    source_snapshot_id: Optional[UUID]
    requester_ref: str
    is_demo: bool
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PublicNeedCard(BaseModel):
    """D10: verified_at human_reviews.created_at (en son approved)."""
    id: UUID
    title: str
    description: str
    quantity: Optional[int]
    unit: Optional[str]
    cost_estimate: Optional[float]
    currency: Optional[str]
    source_type: str
    source_url: str
    is_demo: bool
    provenance: dict
    verified_at: Optional[datetime] = None
    organization_name: Optional[str] = None


class PublicNeedCardsResponse(BaseModel):
    """D9: Pagination'lı public response."""
    items: list[PublicNeedCard]
    pagination: dict


class ReviewCreate(BaseModel):
    """D1: Reviewer X-Reviewer-Id header'ı zorunlu (router'da)."""
    decision: Literal["approved", "rejected", "modified"]
    comment: str = Field(..., min_length=5, max_length=2000)


class ImpactEventCreate(BaseModel):
    need_id: UUID
    action_type: Literal["external_link_click", "donation_confirmed", "fulfillment_confirmed"]
    source_verification_id: UUID
    event_metadata: Optional[dict] = None
