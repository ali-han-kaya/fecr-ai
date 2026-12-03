"""Impact event router'ı — D7 hata kodları, admin auth (D1), Invariant 10."""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from ..db import get_db
from ..models.impact import ImpactEvent
from ..models.need import Need
from ..models.verification import HumanReview
from ..models.enums import NeedStatus
from ..schemas.need import ImpactEventCreate
from ..schemas.impact import ImpactEventOut
from ..services.auth import get_admin
from ..services.audit import log_audit
from ..utils.errors import error_response, ErrorCode
from ..utils.rate_limit import check_rate_limit


router = APIRouter(prefix="/api/v1", tags=["impact"])


@router.post("/impact-events", response_model=ImpactEventOut, status_code=201)
async def create_impact_event(
    payload: ImpactEventCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_admin),
):
    """Yeni impact event. Sadece VERIFIED needs için.

    Invariant 10: source_verification_id geçerli ve bu need'e ait olmalı.
    """
    # Granular rate limit 8/dk (fichr gibi)
    ok, retry = check_rate_limit(request, key="impact", limit=8, window_ms=60_000)
    if not ok:
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=429, content={"error_code": ErrorCode.RATE_LIMITED, "message": f"Too many requests. Retry after {retry}s", "details": {"retry_after": retry}}, headers={"Retry-After": str(retry)})
    need = await db.get(Need, payload.need_id)
    if need is None:
        raise error_response(404, ErrorCode.NEED_NOT_FOUND, f"Need {payload.need_id} not found")

    if need.status != NeedStatus.VERIFIED:
        raise error_response(
            400, ErrorCode.NEED_NOT_VERIFIED,
            f"Need must be VERIFIED for impact events, current={need.status.value}",
        )

    review = await db.get(HumanReview, payload.source_verification_id)
    if review is None or review.need_id != payload.need_id:
        raise error_response(
            400, ErrorCode.SOURCE_VERIFICATION_ID_INVALID,
            "source_verification_id invalid - must reference a human review of this need (invariant 10)",
        )

    event = ImpactEvent(
        need_id=payload.need_id,
        action_type=payload.action_type,
        source_verification_id=payload.source_verification_id,
        event_metadata=payload.event_metadata,
    )
    db.add(event)
    await db.flush()
    await log_audit(db, "impact_event", event.id, payload.action_type, None, {
        "need_id": str(payload.need_id),
        "verification_id": str(payload.source_verification_id),
    })
    await db.commit()
    await db.refresh(event)
    return event
