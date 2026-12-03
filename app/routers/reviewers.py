"""Reviewer router'ı — D1. Admin auth gerekli."""
from uuid import UUID
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..db import get_db
from ..models.reviewer import Reviewer
from ..schemas.reviewer import ReviewerCreate, ReviewerOut
from ..services.auth import get_admin
from ..services.audit import log_audit
from ..utils.errors import error_response, ErrorCode


router = APIRouter(prefix="/api/v1/reviewers", tags=["reviewers"])


@router.post("", response_model=ReviewerOut, status_code=201)
async def create_reviewer(
    payload: ReviewerCreate,
    db: AsyncSession = Depends(get_db),
    admin_key: str = Depends(get_admin),
):
    """Yeni reviewer oluşturur. Email unique."""
    # Email unique check
    existing = await db.execute(select(Reviewer).where(Reviewer.email == payload.email))
    if existing.scalars().first():
        raise error_response(409, ErrorCode.REVIEWER_ALREADY_EXISTS, f"Reviewer with email {payload.email} already exists")

    reviewer = Reviewer(
        email=payload.email,
        display_name=payload.display_name,
        active=True,
    )
    db.add(reviewer)
    await db.flush()
    from uuid import uuid5, NAMESPACE_URL
    actor = uuid5(NAMESPACE_URL, f"admin:{admin_key}")
    await log_audit(db, "reviewer", reviewer.id, "created", actor, {
        "email": reviewer.email,
        "display_name": reviewer.display_name,
    })
    await db.commit()
    await db.refresh(reviewer)
    return reviewer


@router.get("", response_model=list[ReviewerOut])
async def list_reviewers(
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_admin),
):
    result = await db.execute(select(Reviewer).order_by(Reviewer.created_at.desc()))
    return list(result.scalars().all())


@router.get("/{reviewer_id}", response_model=ReviewerOut)
async def get_reviewer(
    reviewer_id: UUID,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_admin),
):
    reviewer = await db.get(Reviewer, reviewer_id)
    if reviewer is None:
        raise error_response(404, "REVIEWER_NOT_FOUND", f"Reviewer {reviewer_id} not found")
    return reviewer


@router.patch("/{reviewer_id}/deactivate", response_model=ReviewerOut)
async def deactivate_reviewer(
    reviewer_id: UUID,
    db: AsyncSession = Depends(get_db),
    admin_key: str = Depends(get_admin),
):
    from uuid import uuid5, NAMESPACE_URL
    actor = uuid5(NAMESPACE_URL, f"admin:{admin_key}")
    reviewer = await db.get(Reviewer, reviewer_id)
    if reviewer is None:
        raise error_response(404, "REVIEWER_NOT_FOUND", f"Reviewer {reviewer_id} not found")
    reviewer.active = False
    await log_audit(db, "reviewer", reviewer.id, "deactivated", actor, {"email": reviewer.email})
    await db.commit()
    await db.refresh(reviewer)
    return reviewer
