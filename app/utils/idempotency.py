"""D8: Idempotency-Key handling.

Aynı (key, endpoint) varsayılan 24 saat (`IDEMPOTENCY_TTL_HOURS`) içinde tekrar gelirse
orijinal response döner.
v0.1'de TTL kontrolü sorgu anında yapılır; v0.2'de cron ile cleanup.
"""
from datetime import datetime, timezone, timedelta
from typing import Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from ..config import IDEMPOTENCY_TTL_HOURS
from ..models.idempotency import IdempotencyKey


async def get_cached_response(
    db: AsyncSession, key: str, endpoint: str
) -> tuple[dict, int] | None:
    """Aynı key + endpoint için cache'lenmiş response varsa döner, yoksa None."""
    now = datetime.now(timezone.utc)
    # Önce expire olmuşları temizle
    await db.execute(
        delete(IdempotencyKey).where(IdempotencyKey.expires_at < now)
    )
    result = await db.execute(
        select(IdempotencyKey).where(
            IdempotencyKey.key == key, IdempotencyKey.endpoint == endpoint
        )
    )
    cached = result.scalars().first()
    if cached is None:
        return None
    return cached.response_json, cached.status_code


async def store_response(
    db: AsyncSession,
    key: str,
    endpoint: str,
    response_json: dict[str, Any],
    status_code: int,
) -> None:
    """Response'u cache'ler."""
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=IDEMPOTENCY_TTL_HOURS)
    record = IdempotencyKey(
        key=key, endpoint=endpoint,
        response_json=response_json, status_code=status_code,
        expires_at=expires_at,
    )
    db.add(record)
    await db.flush()


def is_valid_key(key: str | None) -> bool:
    """Idempotency-Key header'ı geçerli mi? UUID/HEX benzeri 16+ char olmalı."""
    if not key:
        return False
    if len(key) < 16 or len(key) > 255:
        return False
    return all(c.isalnum() or c in "-_" for c in key)
