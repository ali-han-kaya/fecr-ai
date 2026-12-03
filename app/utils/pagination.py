"""D9: Cursor-based pagination.

Cursor = base64(uuid) + ':' + created_at_iso. Deterministic ve
sıralı (created_at DESC, id DESC).
"""
import base64
from datetime import datetime
from uuid import UUID


def encode_cursor(created_at: datetime, need_id: UUID) -> str:
    """Cursor: created_at + id birleşik, base64."""
    raw = f"{created_at.isoformat()}|{str(need_id)}"
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii").rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, UUID] | None:
    """Cursor'u parse eder. None dönerse cursor geçersiz."""
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        raw = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        created_at_str, id_str = raw.split("|", 1)
        return datetime.fromisoformat(created_at_str), UUID(id_str)
    except (ValueError, TypeError, base64.binascii.Error):
        return None


def paginate_query(query, cursor: str | None, limit: int):
    """SQLAlchemy query'sine cursor filtresi uygular (created_at DESC, id DESC)."""
    if cursor:
        decoded = decode_cursor(cursor)
        if decoded is None:
            return query
        cursor_dt, cursor_id = decoded
        # Strict less-than: created_at < cursor_dt OR (created_at = cursor_dt AND id < cursor_id)
        query = query.filter(
            (query.column_descriptions[0]["entity"].created_at < cursor_dt) |
            (
                (query.column_descriptions[0]["entity"].created_at == cursor_dt) &
                (query.column_descriptions[0]["entity"].id < cursor_id)
            )
        )
    return query.order_by(query.column_descriptions[0]["entity"].created_at.desc(),
                          query.column_descriptions[0]["entity"].id.desc()).limit(limit)
