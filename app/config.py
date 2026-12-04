"""Ultra Konfigürasyon — env'den okunur, production fail-closed.

ULTRA: Tüm limitler env override edilebilir. Production'da default key ile ayağa
kalkma engellenir (main.py lifespan'da kontrol).
"""
import os
import warnings
from dotenv import load_dotenv

load_dotenv()


def _positive_int(name: str, default: str) -> int:
    """Env değeri pozitif tamsayı olmalı; aksi halde fail-fast."""
    raw = os.getenv(name, default)
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from exc
    if value <= 0:
        raise ValueError(f"{name} must be a positive integer, got {value}")
    return value

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://fecr:fecr@localhost:5432/fecr"
)
ADMIN_API_KEY = os.getenv("ADMIN_API_KEY", "admin-dev-key-change-me")
ENV = os.getenv("ENV", "development")
IS_PROD = ENV.lower() in ("production", "prod")

# ULTRA: production default key guard
if IS_PROD and ADMIN_API_KEY == "admin-dev-key-change-me":
    warnings.warn(
        "ULTRA GUARD: Production ENV ama ADMIN_API_KEY default! Mutlaka env'de override et.",
        RuntimeWarning,
    )

# CORS — ULTRA: prod'da * yasak, env'de virgülle ayrık liste
_raw_cors = os.getenv("CORS_ALLOW_ORIGINS", "*" if not IS_PROD else "https://fecr.example.com")
CORS_ALLOW_ORIGINS = [o.strip() for o in _raw_cors.split(",") if o.strip()]
if IS_PROD and "*" in CORS_ALLOW_ORIGINS:
    warnings.warn("ULTRA GUARD: prod CORS_ALLOW_ORIGINS '*' içeremez", RuntimeWarning)
    CORS_ALLOW_ORIGINS = ["https://fecr.example.com"]

# D2: Snapshot auto-fetch (saniye / bayt)
SNAPSHOT_FETCH_TIMEOUT = _positive_int("SNAPSHOT_FETCH_TIMEOUT", "10")
SNAPSHOT_MAX_BYTES = _positive_int("SNAPSHOT_MAX_BYTES", str(5 * 1024 * 1024))
SNAPSHOT_ALLOWED_SCHEMES = {"http", "https"}  # ULTRA: javascript/data/file yasak

# D5: Freshness threshold (gün)
FRESHNESS_DAYS = _positive_int("FRESHNESS_DAYS", "7")

# D8: Idempotency TTL (saat)
IDEMPOTENCY_TTL_HOURS = _positive_int("IDEMPOTENCY_TTL_HOURS", "24")

# D9: Pagination
DEFAULT_PAGE_LIMIT = int(os.getenv("DEFAULT_PAGE_LIMIT", "20"))
MAX_PAGE_LIMIT = int(os.getenv("MAX_PAGE_LIMIT", "100"))

# ULTRA: Rate limit
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true"
RATE_LIMIT_REQUESTS_PER_MINUTE = int(os.getenv("RATE_LIMIT_REQUESTS_PER_MINUTE", "60"))

# ULTRA: Logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# ULTRA: Demo izolasyonu sıkı
DEMO_ISOLATION_STRICT = True
