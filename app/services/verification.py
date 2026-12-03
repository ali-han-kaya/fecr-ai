"""Doğrulama kontrolleri servisi — Invariant 4 (doğrulama bütünlüğü).

5 check type: organization, source, need, amount, freshness.
Tümü 'passed' olmadan need VERIFIED'a geçemez.
"""
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..models.verification import VerificationCheck
from ..models.enums import CheckType, CheckStatus


CHECK_TYPES: list[CheckType] = list(CheckType)


async def ensure_checks_exist(db: AsyncSession, need_id: UUID) -> list[VerificationCheck]:
    """5 check type için pending kayıt oluşturur (yoksa)."""
    result = await db.execute(select(VerificationCheck).where(VerificationCheck.need_id == need_id))
    existing = {c.check_type for c in result.scalars().all()}
    for ct in CHECK_TYPES:
        if ct not in existing:
            db.add(VerificationCheck(need_id=need_id, check_type=ct, status=CheckStatus.pending))
    await db.flush()
    result2 = await db.execute(select(VerificationCheck).where(VerificationCheck.need_id == need_id))
    return list(result2.scalars().all())


async def all_checks_passed(db: AsyncSession, need_id: UUID) -> bool:
    """Tüm 5 check type 'passed' mı? Biri bile pending/failed ise False."""
    result = await db.execute(select(VerificationCheck).where(VerificationCheck.need_id == need_id))
    checks = list(result.scalars().all())
    if len(checks) < len(CHECK_TYPES):
        return False
    return all(c.status == CheckStatus.passed for c in checks)


async def set_check(
    db: AsyncSession,
    need_id: UUID,
    check_type: CheckType,
    status: CheckStatus,
    performed_by: UUID | None = None,
    details: dict | None = None,
) -> VerificationCheck:
    """Bir check'in durumunu günceller (yoksa oluşturur)."""
    result = await db.execute(
        select(VerificationCheck).where(
            VerificationCheck.need_id == need_id,
            VerificationCheck.check_type == check_type,
        )
    )
    check = result.scalars().first()
    if check is None:
        check = VerificationCheck(
            need_id=need_id, check_type=check_type, status=status,
            performed_by=performed_by, details=details,
        )
        db.add(check)
    else:
        check.status = status
        if performed_by is not None:
            check.performed_by = performed_by
        if details is not None:
            check.details = details
    await db.flush()
    return check
