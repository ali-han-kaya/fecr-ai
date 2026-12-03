"""D1: Auth dependency'leri.

- get_admin: X-Admin-Key header'ı env'deki ADMIN_API_KEY ile karşılaştırır.
- get_reviewer: X-Reviewer-Id header'ı zorunlu, reviewers tablosunda aktif mi kontrol eder.

Header YOKSA veya eşleşmiyorsa 401/403 döner — uuid4 fallback YOK.
"""
from uuid import UUID
from fastapi import Header, HTTPException, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..db import get_db
from ..config import ADMIN_API_KEY
from ..models.reviewer import Reviewer


async def get_admin(
    x_admin_key: str = Header(..., description="Admin API key (env: ADMIN_API_KEY)"),
) -> str:
    """D1: X-Admin-Key header zorunlu. Eşleşmezse 403."""
    if x_admin_key != ADMIN_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error_code": "ADMIN_KEY_INVALID", "message": "X-Admin-Key header invalid or missing"},
        )
    return x_admin_key


async def get_reviewer(
    x_reviewer_id: str = Header(..., description="Reviewer UUID from /api/v1/reviewers"),
    db: AsyncSession = Depends(get_db),
) -> Reviewer:
    """D1: X-Reviewer-Id header ZORUNLU. Aktif reviewer değilse 401.

    Kritik: header eksikse veya parse edilemiyorsa 401 — uuid4 fallback YOK.
    """
    if not x_reviewer_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error_code": "REVIEWER_ID_MISSING", "message": "X-Reviewer-Id header required"},
        )
    try:
        reviewer_uuid = UUID(x_reviewer_id)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error_code": "REVIEWER_ID_INVALID", "message": "X-Reviewer-Id must be a valid UUID"},
        )
    result = await db.execute(select(Reviewer).where(Reviewer.id == reviewer_uuid))
    reviewer = result.scalars().first()
    if reviewer is None or not reviewer.active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error_code": "REVIEWER_NOT_FOUND", "message": "Reviewer not found or inactive"},
        )
    return reviewer
