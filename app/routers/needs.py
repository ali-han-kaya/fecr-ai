"""Need router'ı — D1 (POST anonim; okuma admin + kurum kapsamı), D4 (PII guard; hedef 422, v0.1'de 500), D8 (idempotency), Invariant 1 (PII), 7 (source URL), 8 (idempotency)."""
from uuid import UUID
from fastapi import APIRouter, Depends, Header
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_db
from ..models.need import Need
from ..models.organization import Organization
from ..models.enums import NeedStatus
from ..schemas.need import NeedCreate, NeedOut
from ..utils.source import create_snapshot
from ..utils.pii import contains_pii
from ..utils.idempotency import get_cached_response, store_response, is_valid_key
from ..utils.errors import error_response, ErrorCode
from ..services.audit import log_audit
from ..services.auth import OrgScope, get_org_scope
from ..services.verification import ensure_checks_exist


router = APIRouter(prefix="/api/v1/needs", tags=["needs"])


@router.post("", response_model=NeedOut, status_code=201)
async def create_need(
    payload: NeedCreate,
    idempotency_key: str | None = Header(None, alias="Idempotency-Key", description="D8: 16-255 char alphanumeric"),
    db: AsyncSession = Depends(get_db),
):
    """Yeni ihtiyaç. Invariant 7: source_url zorunlu, PII yok, idempotency opsiyonel."""
    # D8: Idempotency check
    if idempotency_key:
        if not is_valid_key(idempotency_key):
            raise error_response(400, ErrorCode.IDEMPOTENCY_KEY_INVALID, "Idempotency-Key must be 16-255 chars, alphanumeric or -_")
        cached = await get_cached_response(db, idempotency_key, "POST /api/v1/needs")
        if cached is not None:
            response_json, status_code = cached
            return JSONResponse(status_code=status_code, content=response_json)

    # Org exists?
    org = await db.get(Organization, payload.organization_id)
    if org is None:
        raise error_response(404, ErrorCode.ORG_NOT_FOUND, f"Organization {payload.organization_id} not found")

    # Invariant 7: source_url zorunlu
    if not payload.source_url:
        raise error_response(400, ErrorCode.SOURCE_URL_REQUIRED, "source_url required (invariant 7)")

    # D4: PII check (Pydantic zaten yapar ama burada da savunma)
    is_pii, pattern = contains_pii(payload.requester_ref)
    if is_pii:
        raise error_response(422, ErrorCode.PII_DETECTED, f"requester_ref PII içeremez (pattern: {pattern})")

    # Snapshot: varsa kullan, yoksa oluştur (D2)
    snap = None
    if payload.source_snapshot_id:
        snap = payload.source_snapshot_id
    else:
        s = await create_snapshot(db, str(payload.source_url), payload.description)
        snap = s.id

    need = Need(
        organization_id=payload.organization_id,
        title=payload.title,
        description=payload.description,
        quantity=payload.quantity,
        unit=payload.unit,
        cost_estimate=payload.cost_estimate,
        currency=payload.currency,
        source_type=payload.source_type,
        source_url=str(payload.source_url),
        source_snapshot_id=snap,
        requester_ref=payload.requester_ref,
        is_demo=payload.is_demo,
        status=NeedStatus.SUBMITTED,
    )
    db.add(need)
    await db.flush()
    await ensure_checks_exist(db, need.id)
    await log_audit(db, "need", need.id, "created", None, {
        "status": "SUBMITTED",
        "is_demo": need.is_demo,
        "organization_id": str(need.organization_id),
    })
    await db.commit()
    await db.refresh(need)

    response = NeedOut.model_validate(need).model_dump(mode="json")

    # D8: Cache response
    if idempotency_key and is_valid_key(idempotency_key):
        await store_response(db, idempotency_key, "POST /api/v1/needs", response, 201)
        await db.commit()

    return response


@router.get("/{need_id:uuid}", response_model=NeedOut)
async def get_need(
    need_id: UUID,
    db: AsyncSession = Depends(get_db),
    scope: OrgScope = Depends(get_org_scope),
):
    """İhtiyaç detayı. Admin anahtarı + X-Organization-Id kapsamı zorunlu."""
    need = await db.get(Need, need_id)
    if need is None or need.organization_id != scope.organization_id:
        raise error_response(404, ErrorCode.NEED_NOT_FOUND, f"Need {need_id} not found")
    return need
