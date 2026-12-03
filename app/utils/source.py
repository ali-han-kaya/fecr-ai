"""D2 hibrit snapshot.

İki mod:
1. Auto-fetch: URL verilir, httpx ile içerik çekilir, SHA-256 hesaplanır.
2. Manual: {url, raw_content} verilir, içerik admin tarafından sağlanır.

fetch_status: 'auto_fetched' | 'manual' | 'auto_failed'
"""
import hashlib
import logging
from datetime import datetime, timezone
import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.organization import SourceSnapshot

logger = logging.getLogger(__name__)

# D2: Auto-fetch timeout ve boyut limiti
FETCH_TIMEOUT_SECONDS = 10
MAX_CONTENT_BYTES = 5 * 1024 * 1024  # 5 MB


def compute_content_hash(content: str) -> str:
    """SHA-256 hash, normalize edilmiş içerik."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


async def _auto_fetch(url: str) -> tuple[str, str]:
    """URL'den içerik çeker. Returns (content, error_or_empty)."""
    try:
        async with httpx.AsyncClient(timeout=FETCH_TIMEOUT_SECONDS, follow_redirects=True) as client:
            response = await client.get(url, headers={"User-Agent": "FECR-MISKIN/0.1 (+provenance)"})
            if response.status_code >= 400:
                return "", f"HTTP {response.status_code}"
            content_bytes = response.content[:MAX_CONTENT_BYTES]
            return content_bytes.decode("utf-8", errors="replace"), ""
    except (httpx.HTTPError, httpx.TimeoutException) as e:
        return "", f"{type(e).__name__}: {str(e)[:200]}"
    except Exception as e:  # noqa: BLE001
        return "", f"{type(e).__name__}: {str(e)[:200]}"


async def create_snapshot(
    db: AsyncSession,
    url: str,
    raw_content: str | None = None,
) -> SourceSnapshot:
    """Snapshot oluşturur. Hibrit mod:

    - raw_content None ise: auto-fetch dene
    - raw_content varsa: manual mod
    - raw_content boş string ise: sadece URL hash'le (minimal snapshot)
    """
    fetch_status = "manual"
    fetch_error: str | None = None
    fetched_at: datetime | None = None
    content = raw_content or ""

    if raw_content is None:
        # Auto-fetch dene
        fetched_content, error = await _auto_fetch(url)
        fetched_at = datetime.now(timezone.utc)
        if error:
            fetch_status = "auto_failed"
            fetch_error = error
            content = url  # fallback: URL'i hash'le
            logger.warning(f"snapshot auto_fetch failed url={url} error={error}")
        else:
            fetch_status = "auto_fetched"
            content = fetched_content

    h = compute_content_hash(content)
    snap = SourceSnapshot(
        url=url,
        content_hash=h,
        raw_content=content if content != url else None,  # sadece gerçek içerik sakla
        fetch_status=fetch_status,
        fetched_at=fetched_at,
        fetch_error=fetch_error,
    )
    db.add(snap)
    await db.flush()
    return snap
