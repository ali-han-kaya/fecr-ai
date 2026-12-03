"""Deterministik State Machine — Invariant 3 (geçişler) ve 5 (tazelik).

Invariant 4 `verification.py`, Invariant 6 `reviews.py` içinde uygulanır.

D5: v0.1'de scheduler yok. Freshness check review anında yapılır:
created_at > FRESHNESS_DAYS ise otomatik EXPIRED transition.

D5'teki scheduler'lı transition'lar (SUBMITTED -> EXPIRED, VERIFIED -> EXPIRED)
spec'te dormant — v0.1'de yalnızca review-anı freshness aktif.
"""
from datetime import datetime, timezone, timedelta
from ..models.enums import NeedStatus


# D5: 7 gün — review anında freshness kontrolü
FRESHNESS_DAYS = 7

# Geçerli transition'lar — invariant 3
# VERIFIED doğrudan yazılamaz, sadece IN_REVIEW + tüm checks passed sonrası türetilir
VALID_TRANSITIONS: dict[NeedStatus, list[NeedStatus]] = {
    NeedStatus.SUBMITTED: [NeedStatus.IN_REVIEW, NeedStatus.EXPIRED],
    NeedStatus.IN_REVIEW: [NeedStatus.VERIFIED, NeedStatus.REJECTED],
    NeedStatus.VERIFIED: [NeedStatus.ARCHIVED, NeedStatus.EXPIRED],
    NeedStatus.REJECTED: [],
    NeedStatus.EXPIRED: [],
    NeedStatus.ARCHIVED: [],
}


def can_transition(current: NeedStatus | str, target: NeedStatus | str) -> bool:
    """Transition geçerli mi? target current'tan türetilebilir mi?"""
    if isinstance(current, str):
        current = NeedStatus(current)
    if isinstance(target, str):
        target = NeedStatus(target)
    return target in VALID_TRANSITIONS.get(current, [])


def is_fresh(created_at: datetime, now: datetime | None = None) -> bool:
    """D5: created_at > FRESHNESS_DAYS gün ise stale, false döner."""
    if now is None:
        now = datetime.now(timezone.utc)
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    age = now - created_at
    return age <= timedelta(days=FRESHNESS_DAYS)


def is_verified_writable() -> bool:
    """Invariant 3/6: VERIFIED doğrudan yazılamaz; yazma yalnız insan kapısından türetilir."""
    return False
