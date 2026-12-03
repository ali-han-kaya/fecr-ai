"""D3: Organization şemaları + partner PATCH."""
from pydantic import BaseModel, Field, HttpUrl
from uuid import UUID
from datetime import datetime, date
from typing import Optional


class OrganizationCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    source_url: HttpUrl
    source_snapshot_id: Optional[UUID] = None
    # is_partner POST'ta ASLA kabul edilmez — invariant 11


class OrganizationPartnerUpdate(BaseModel):
    """D3: PATCH /organizations/{id}/partner-status payload.

    is_partner=true için partnership_doc_url zorunlu (uygulama katmanı kontrol eder).
    """
    is_partner: bool
    partnership_doc_url: Optional[HttpUrl] = None
    partner_since: Optional[date] = None


class OrganizationOut(BaseModel):
    id: UUID
    name: str
    is_partner: bool
    source_url: str
    source_snapshot_id: Optional[UUID] = None
    partnership_doc_url: Optional[str] = None
    partner_since: Optional[date] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
