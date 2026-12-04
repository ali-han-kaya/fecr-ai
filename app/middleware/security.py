"""ULTRA Security Middleware.

- Security headers (HSTS, X-Frame-Options, CSP minimal, vb.)
- Request-ID (X-Request-Id yoksa üret, response'a ekle)
- Basit in-memory rate limit (IP başına 60/dk default)
"""
import time
import uuid
from collections import defaultdict, deque
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from ..config import RATE_LIMIT_ENABLED, RATE_LIMIT_REQUESTS_PER_MINUTE


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Request-ID
        req_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
        request.state.request_id = req_id

        response: Response = await call_next(request)

        # Security headers — ULTRA
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Request-Id"] = req_id
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        # HSTS sadece https'te anlamlı — her zaman ekle, browser http'te yoksayar
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
        # Minimal CSP — API olduğu için katı; /docs Swagger UI CDN'ini kullanır.
        csp = "default-src 'none'; frame-ancestors 'none'"
        if request.url.path == "/docs" or request.url.path.startswith("/docs/"):
            csp = (
                "default-src 'none'; "
                "script-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; "
                "style-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; "
                "img-src 'self' https://fastapi.tiangolo.com data:; "
                "font-src 'self' data:; "
                "connect-src 'self'; "
                "frame-ancestors 'none'"
            )
        response.headers["Content-Security-Policy"] = csp
        # Cache control for API — no-store for mutating, ama burada global no-cache değil
        if request.method in ("POST", "PATCH", "DELETE", "PUT"):
            response.headers["Cache-Control"] = "no-store"
        return response


# Basit sliding-window rate limiter — prod'da Redis'e geç (TODO)
_rate_buckets: dict[str, deque] = defaultdict(deque)
CLEAN_INTERVAL = 300  # 5dk
_last_clean = time.monotonic()


def _is_rate_limited(ip: str) -> bool:
    if not RATE_LIMIT_ENABLED:
        return False
    now = time.monotonic()
    global _last_clean
    # Periyodik temizlik
    if now - _last_clean > CLEAN_INTERVAL:
        _last_clean = now
        for k in list(_rate_buckets.keys()):
            dq = _rate_buckets[k]
            while dq and now - dq[0] > 60:
                dq.popleft()
            if not dq:
                del _rate_buckets[k]

    dq = _rate_buckets[ip]
    # 60sn pencere temizle
    while dq and now - dq[0] > 60:
        dq.popleft()
    if len(dq) >= RATE_LIMIT_REQUESTS_PER_MINUTE:
        return True
    dq.append(now)
    return False


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Probe uçları limit dışı: healthcheck'ler 60/dk bütçesini tüketmemeli.
        path = request.url.path
        if path in ("/health", "/ready", "/") or path.startswith("/health/"):
            return await call_next(request)
        client_ip = request.client.host if request.client else "unknown"
        # X-Forwarded-For varsa ilk IP
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            client_ip = forwarded.split(",")[0].strip()
        if _is_rate_limited(client_ip):
            from fastapi.responses import JSONResponse
            return JSONResponse(
                status_code=429,
                content={
                    "error_code": "RATE_LIMITED",
                    "message": f"Too many requests. Limit {RATE_LIMIT_REQUESTS_PER_MINUTE}/min",
                },
                headers={"Retry-After": "60", "X-Request-Id": getattr(request.state, "request_id", "")},
            )
        return await call_next(request)
