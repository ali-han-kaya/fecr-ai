"""Audit log servisi - her state değişikliği, doğrulama ve eylem buradan yazılır.

D7: Standardize edilmiş JSON metadata kullanır (previous_status, new_status,
reviewer_id, decision, vb.).
"""
from uuid import UUID
from typing import Any
from sqlalchemy.ext.asyncio import AsyncSession
from ..models.audit import AuditLog


async def log_audit(
    db: AsyncSession,
    entity_type: str,
    entity_id: UUID,
    action: str,
    actor_id: UUID | None = None,
    event_metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Audit log kaydı oluşturur. D7 uyumlu metadata alır.

    D7 standard metadata örneği:
    {
        "previous_status": "IN_REVIEW",
        "new_status": "VERIFIED",
        "verification_checks": [...],
        "reviewer_id": "uuid",
        "decision": "approved",
        "timestamp": "2026-08-30T14:22:10Z"
    }
    """
    entry = AuditLog(
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        actor_id=actor_id,
        event_metadata=event_metadata,
    )
    db.add(entry)
    await db.flush()
    return entry
