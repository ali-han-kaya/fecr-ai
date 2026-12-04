"""Organization router'ı — D1 (admin auth), D3 (partner PATCH), Invariant 11.

POST /api/v1/organizations: is_partner ASLA kabul edilmez (default false).
PATCH /api/v1/organizations/{id}/partner-status: is_partner true/false, doc zorunlu.
"""
from uuid import UUID
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..db import get_db
from ..models.organization import Organization
from ..schemas.organization import (
    OrganizationCreate, OrganizationPartnerUpdate, OrganizationOut,
)
from ..utils.source import create_snapshot
from ..utils.errors import error_response, ErrorCode
from ..services.auth import OrgScope, get_admin, get_org_scope
from ..services.audit import log_audit


router = APIRouter(prefix="/api/v1/organizations", tags=["organizations"])


@router.post("", response_model=OrganizationOut, status_code=201)
async def create_organization(
    payload: OrganizationCreate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_admin),
):
    """Yeni kurum oluşturur. is_partner her zaman false (invariant 11)."""
    snap = await create_snapshot(db, str(payload.source_url), None)
    org = Organization(
        name=payload.name,
        source_url=str(payload.source_url),
        source_snapshot_id=snap.id,
        is_partner=False,  # invariant 11 — POST'ta hardcoded
    )
    db.add(org)
    await db.flush()
    await log_audit(db, "organization", org.id, "created", None, {
        "name": org.name,
        "source_url": org.source_url,
        "is_partner": False,
        "snapshot_id": str(snap.id),
    })
    await db.commit()
    await db.refresh(org)
    return org


@router.patch("/{org_id}/partner-status", response_model=OrganizationOut)
async def update_partner_status(
    org_id: UUID,
    payload: OrganizationPartnerUpdate,
    db: AsyncSession = Depends(get_db),
    admin_key: str = Depends(get_admin),
):
    """D3: Partner durumunu günceller. is_partner=true için doc URL zorunlu.

    Tüm geçişler audit_logs'a yazılır.
    """
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalars().first()
    if org is None:
        raise error_response(404, ErrorCode.ORG_NOT_FOUND, f"Organization {org_id} not found")

    prev = {
        "is_partner": org.is_partner,
        "partnership_doc_url": org.partnership_doc_url,
        "partner_since": str(org.partner_since) if org.partner_since else None,
    }

    # D3: is_partner=true için partnership_doc_url zorunlu
    if payload.is_partner and not payload.partnership_doc_url:
        raise error_response(
            422, ErrorCode.PARTNERSHIP_DOC_REQUIRED,
            "is_partner=true requires partnership_doc_url",
        )

    org.is_partner = payload.is_partner
    org.partnership_doc_url = str(payload.partnership_doc_url) if payload.partnership_doc_url else None
    org.partner_since = payload.partner_since
    # actor olarak admin_key kullanıyoruz (sentinel UUID); prod'da admin user_id mapping gerekir
    from uuid import uuid5, NAMESPACE_URL
    actor = uuid5(NAMESPACE_URL, f"admin:{admin_key}")
    org.partner_added_by = actor

    await log_audit(db, "organization", org.id, "partner_status_updated", actor, {
        "previous": prev,
        "new": {
            "is_partner": org.is_partner,
            "partnership_doc_url": org.partnership_doc_url,
            "partner_since": str(org.partner_since) if org.partner_since else None,
        },
    })
    await db.commit()
    await db.refresh(org)
    return org


@router.get("/{org_id}", response_model=OrganizationOut)
async def get_organization(
    org_id: UUID,
    db: AsyncSession = Depends(get_db),
    scope: OrgScope = Depends(get_org_scope),
):
    """Kurum detayı. Admin anahtarı + X-Organization-Id kapsamı zorunlu."""
    if org_id != scope.organization_id:
        raise error_response(404, ErrorCode.ORG_NOT_FOUND, f"Organization {org_id} not found")
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalars().first()
    if org is None:
        raise error_response(404, ErrorCode.ORG_NOT_FOUND, f"Organization {org_id} not found")
    return org
