"""Granular rate limit — fichr/src/lib/rate-limit.ts uyarlaması.

Fichr: in-memory sliding window, key: `${key}:${clientIp}`, limit 8/60s per LLM route.
Ultra: aynı mantık Python'da, fecr review/impact için.
Global middleware 60/dk kalıyor, buna ek olarak hassas rotalarda 8/dk kova uygulanır.
"""
import time
from collections import defaultdict

# bucket -> list[timestamp float]
_buckets: dict[str, list[float]] = defaultdict(list)


def _client_ip_from_headers(headers) -> str:
    # headers dict-like
    fwd = headers.get("x-forwarded-for") or headers.get("X-Forwarded-For") if isinstance(headers, dict) else None
    if fwd:
        # Starlette request.headers case-insensitive
        fwd = headers.get("x-forwarded-for") if "x-forwarded-for" in headers else headers.get("X-Forwarded-For")
        if fwd:
            return fwd.split(",")[0].strip()
    # fallback için headers may be Starlette Headers
    try:
        # Starlette Headers
        fwd2 = headers.get("x-forwarded-for")
        if fwd2:
            return fwd2.split(",")[0].strip()
    except Exception:
        pass
    return "local"


def check_rate_limit(request, key: str, limit: int = 8, window_ms: int = 60_000) -> tuple[bool, int]:
    """
    Returns (ok, retry_after_seconds).
    ok True ise istek kabul, bucket'e eklendi.
    ok False ise limit aşıldı, retry_after saniye.
    """
    now = time.time() * 1000  # ms
    # IP çöz
    try:
        ip = request.headers.get("x-forwarded-for", "")
        if ip:
            ip = ip.split(",")[0].strip()
        else:
            # Starlette Request client
            ip = request.client.host if request.client else "local"
            # X-Forwarded-For header varsa onu kullan (proxy arkasında)
            xff = request.headers.get("x-forwarded-for")
            if xff:
                ip = xff.split(",")[0].strip()
    except Exception:
        ip = "local"

    bucket_key = f"{key}:{ip}"
    timestamps = _buckets.get(bucket_key, [])

    # prune expired
    window_start = now - window_ms
    in_window = [ts for ts in timestamps if ts > window_start]

    if len(in_window) >= limit:
        oldest = in_window[0]
        retry_ms = (oldest + window_ms) - now
        retry_s = max(1, int((retry_ms + 999) // 1000))
        # prune kaydedilmeden dön
        _buckets[bucket_key] = in_window
        return False, retry_s

    in_window.append(now)
    _buckets[bucket_key] = in_window
    return True, 0


def _get_ip_from_request(request) -> str:
    try:
        xff = request.headers.get("x-forwarded-for")
        if xff:
            return xff.split(",")[0].strip()
        if request.client:
            return request.client.host
    except Exception:
        pass
    return "local"
