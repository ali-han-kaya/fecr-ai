"""Review router'ı — D1 (reviewer auth zorunlu), B1 (uuid4 fallback YOK), B3 (freshness FRESHNESS_DAYS).

Tüm review aksiyonları audit_logs'a yazılır.
State machine: VERIFIED doğrudan yazılamaz, sadece tüm checks passed + human approved sonrası türetilir.
"""
from uuid import UUID
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..config import FRESHNESS_DAYS
from ..db import get_db
from ..models.need import Need
from ..models.verification import HumanReview, VerificationCheck
from ..models.reviewer import Reviewer
from ..models.enums import NeedStatus, CheckStatus, Decision
from ..schemas.need import ReviewCreate, NeedOut
from ..services.state_machine import can_transition, is_fresh
from ..services.verification import all_checks_passed
from ..services.audit import log_audit
from ..services.auth import get_reviewer
from ..utils.errors import error_response, ErrorCode
from ..utils.rate_limit import check_rate_limit


router = APIRouter(prefix="/api/v1/needs", tags=["reviews"])


async def _ensure_fresh_or_expire(db: AsyncSession, need: Need, reviewer_id: UUID) -> bool:
    """B3: created_at > FRESHNESS_DAYS gün ise otomatik EXPIRED. Returns True if expired."""
    if not is_fresh(need.created_at):
        prev = need.status
        need.status = NeedStatus.EXPIRED
        await log_audit(db, "need", need.id, "expired", reviewer_id, {
            "previous_status": prev.value,
            "new_status": "EXPIRED",
            "reason": f"freshness > {FRESHNESS_DAYS} days",
        })
        await db.commit()
        return True
    return False


@router.post("/{need_id}/review", response_model=NeedOut)
async def review_need(
    need_id: UUID,
    payload: ReviewCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    reviewer: Reviewer = Depends(get_reviewer),  # B1: X-Reviewer-Id zorunlu
):
    """B1: Reviewer auth zorunlu. uuid4 fallback YOK.

    Akış:
    1. Need yoksa 404
    2. B3: Freshness check → EXPIRED ise 409 döner
    3. SUBMITTED → IN_REVIEW otomatik
    4. Decision uygulanır:
       - approved: tüm checks passed + transition geçerli → VERIFIED
       - rejected: transition geçerli → REJECTED
       - modified: stays IN_REVIEW
    """
    # Granular rate limit 8/dk (fichr gibi) — global 60/dk üstüne
    ok, retry = check_rate_limit(request, key="review", limit=8, window_ms=60_000)
    if not ok:
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=429, content={"error_code": ErrorCode.RATE_LIMITED, "message": f"Too many requests. Retry after {retry}s", "details": {"retry_after": retry}}, headers={"Retry-After": str(retry)})
    need = await db.get(Need, need_id)
    if need is None:
        raise error_response(404, ErrorCode.NEED_NOT_FOUND, f"Need {need_id} not found")

    # B3: Freshness check
    if await _ensure_fresh_or_expire(db, need, reviewer.id):
        raise error_response(409, ErrorCode.NEED_EXPIRED, f"Need expired (created_at > {FRESHNESS_DAYS} days)")

    # SUBMITTED → IN_REVIEW otomatik
    if need.status == NeedStatus.SUBMITTED:
        if not can_transition(need.status, NeedStatus.IN_REVIEW):
            raise error_response(409, ErrorCode.INVALID_STATE_TRANSITION, "Cannot transition to IN_REVIEW")
        need.status = NeedStatus.IN_REVIEW
        await log_audit(db, "need", need.id, "in_review", reviewer.id, {
            "previous": "SUBMITTED",
            "new": "IN_REVIEW",
        })

    if need.status != NeedStatus.IN_REVIEW:
        raise error_response(
            409, ErrorCode.NOT_IN_REVIEWABLE_STATE,
            f"Need not in reviewable state, current={need.status.value}",
        )

    review = HumanReview(
        need_id=need.id,
        reviewer_id=reviewer.id,
        decision=Decision(payload.decision),
        comment=payload.comment,
    )
    db.add(review)
    await db.flush()

    if payload.decision == "approved":
        # Invariant 4: tüm checks passed olmalı
        if not await all_checks_passed(db, need.id):
            raise error_response(
                400, ErrorCode.CHECKS_NOT_PASSED,
                "Cannot VERIFY: not all verification_checks passed. Update checks first.",
            )
        if not can_transition(need.status, NeedStatus.VERIFIED):
            raise error_response(409, ErrorCode.INVALID_STATE_TRANSITION, "Cannot transition to VERIFIED")
        prev_status = need.status
        need.status = NeedStatus.VERIFIED
        await log_audit(db, "need", need.id, "verified", reviewer.id, {
            "previous_status": prev_status.value,
            "new_status": "VERIFIED",
            "review_id": str(review.id),
            "decision": "approved",
        })
    elif payload.decision == "rejected":
        if not can_transition(need.status, NeedStatus.REJECTED):
            raise error_response(409, ErrorCode.INVALID_STATE_TRANSITION, "Cannot transition to REJECTED")
        prev_status = need.status
        need.status = NeedStatus.REJECTED
        await log_audit(db, "need", need.id, "rejected", reviewer.id, {
            "previous_status": prev_status.value,
            "new_status": "REJECTED",
            "comment": payload.comment,
        })
    elif payload.decision == "modified":
        # Stays IN_REVIEW
        await log_audit(db, "need", need.id, "modified", reviewer.id, {
            "decision": "modified",
            "comment": payload.comment,
        })

    await db.commit()
    await db.refresh(need)
    return need


@router.post("/{need_id}/checks/{check_type}/{status}")
async def update_check(
    need_id: UUID,
    check_type: str,
    status: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    reviewer: Reviewer = Depends(get_reviewer),
):
    """Reviewer bir check'i günceller. Audit log yazılır."""
    # Granular rate limit 8/dk (fichr gibi)
    ok, retry = check_rate_limit(request, key="checks", limit=8, window_ms=60_000)
    if not ok:
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=429, content={"error_code": ErrorCode.RATE_LIMITED, "message": f"Too many requests. Retry after {retry}s", "details": {"retry_after": retry}}, headers={"Retry-After": str(retry)})
    # Enum validation
    from ..models.enums import CheckType
    try:
        ct = CheckType(check_type)
        st = CheckStatus(status)
    except ValueError:
        raise error_response(400, ErrorCode.INVALID_CHECK_TYPE if status not in [c.value for c in CheckStatus] else ErrorCode.INVALID_CHECK_STATUS,
                             f"Invalid check_type={check_type} or status={status}")

    result = await db.execute(
        select(VerificationCheck).where(
            VerificationCheck.need_id == need_id,
            VerificationCheck.check_type == ct,
        )
    )
    check = result.scalars().first()
    prev_status = check.status.value if check else None
    if check is None:
        check = VerificationCheck(need_id=need_id, check_type=ct, status=st, performed_by=reviewer.id)
        db.add(check)
    else:
        check.status = st
        check.performed_by = reviewer.id

    await log_audit(db, "verification_check", check.id, "updated", reviewer.id, {
        "need_id": str(need_id),
        "check_type": check_type,
        "previous_status": prev_status,
        "new_status": status,
    })
    await db.commit()
    return {
        "need_id": str(need_id),
        "check_type": check_type,
        "status": status,
        "performed_by": str(reviewer.id),
    }
