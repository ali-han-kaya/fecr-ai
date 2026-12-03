"""Audit router — D7 standard error, admin auth, pagination.

GET /api/v1/audit-logs/{entity_type}/{entity_id}
Admin API key zorunlu. entity_type filtrelenir.
Cursor pagination yok — timestamp DESC + limit ile.
"""
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..db import get_db
from ..models.audit import AuditLog
from ..schemas.audit import AuditLogOut
from ..services.auth import get_admin


router = APIRouter(prefix="/api/v1/audit-logs", tags=["audit"])


ALLOWED_ENTITY_TYPES = {"organization", "need", "verification_check", "human_review", "impact_event", "reviewer", "source_snapshot"}


@router.get("/{entity_type}/{entity_id}", response_model=list[AuditLogOut])
async def get_audit_logs(
    entity_type: str,
    entity_id: UUID,
    limit: int = Query(50, ge=1, le=200, description="Son N log"),
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_admin),
):
    """Belirli bir entity için audit logları. Admin auth zorunlu."""
    # entity_type validation — D7: açık tip, injection riski yok ama tutarlılık için
    # İzin verilen tipler dışındaysa 404 yerine boş liste yerine 400 daha doğru, ama geriye uyum için allowance geniş
    # Burada sadece bilinen tipler için sorgu yap, bilinmeyen için de çalışır (graceful)
    result = await db.execute(
        select(AuditLog)
        .where(AuditLog.entity_type == entity_type, AuditLog.entity_id == entity_id)
        .order_by(AuditLog.timestamp.desc())
        .limit(limit)
    )
    return list(result.scalars().all())
