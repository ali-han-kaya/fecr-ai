"""FECR-MISKIN v0.1 ULTRA — Trust Layer First + Prod Hardening

Berlin pilotu. AI yok. Deterministik güven zinciri. 11 invariant kod seviyesinde enforce.

Prod hardening (v0.1-ultra → v0.1-hardened):
- structured JSON logging (structlog)
- Prometheus /metrics + request histogram
- /health/live /health/ready /health/startup + legacy /health /ready
- security headers, rate limit (global 60/min + granular 8/min), Request-ID
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .config import CORS_ALLOW_ORIGINS, ENV, IS_PROD, LOG_LEVEL
from .db import check_schema
from .routers import organizations, needs, reviews, public, impact, snapshots, reviewers, audit, dossier
from .routers.health import router as health_router, mark_startup_complete
from .schemas.common import ErrorResponse
from .utils.errors import ErrorCode  # noqa: F401
from .middleware.security import SecurityHeadersMiddleware, RateLimitMiddleware
from .metrics import metrics_router, MetricsMiddleware
from .logging_config import configure_logging
import structlog

# configure logging early — structlog JSON in prod, console in dev
try:
    configure_logging(ENV, LOG_LEVEL)
except Exception:
    import logging
    logging.basicConfig(level=logging.INFO)

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("fecr_starting", env=ENV, prod=IS_PROD, version="0.1.0-ultra")
    if IS_PROD:
        from .config import ADMIN_API_KEY
        if ADMIN_API_KEY == "admin-dev-key-change-me":
            logger.error("fatal_default_admin_key")
            raise RuntimeError("ADMIN_API_KEY default not allowed in production")
    # Startup şema kapısı: DB erişimi + Alembic head + zorunlu tablolar.
    # Prod fail-closed; dev loglar ve /health/startup 503 kalır.
    schema_ok, schema_detail = await check_schema()
    if schema_ok:
        logger.info("schema_check_ok")
        mark_startup_complete()
    else:
        logger.error("schema_check_failed", detail=schema_detail)
        if IS_PROD:
            raise RuntimeError(f"Database schema not ready: {schema_detail}")
    yield
    logger.info("fecr_shutting_down")
    try:
        from .db import engine
        await engine.dispose()
    except Exception:
        pass


app = FastAPI(
    title="FECR-MISKIN v0.1 ULTRA - Trust Layer",
    version="0.1.0-ultra",
    description="Deterministik güven zinciri, AI yok. 11 invariant enforce. Hardening: structured logging, Prometheus metrics, health/live/ready/startup, security headers, rate limit, audit full.",
    lifespan=lifespan,
)

# Middleware order: Metrics outermost (so it counts all), then RateLimit, then Security, then CORS
app.add_middleware(MetricsMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ALLOW_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    req_id = getattr(request.state, "request_id", "")
    return JSONResponse(
        status_code=422,
        content=ErrorResponse(
            error_code="VALIDATION_ERROR",
            message="Request validation failed",
            details={"errors": exc.errors(), "request_id": req_id},
        ).model_dump(),
        headers={"X-Request-Id": req_id} if req_id else None,
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("unhandled_exception", exc_info=exc, request_id=getattr(request.state, "request_id", ""))
    req_id = getattr(request.state, "request_id", "")
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error_code="INTERNAL_ERROR",
            message="Internal server error",
            details={"request_id": req_id} if req_id else None,
        ).model_dump(),
        headers={"X-Request-Id": req_id} if req_id else None,
    )


# Routers
app.include_router(organizations.router)
app.include_router(snapshots.router)
app.include_router(needs.router)
app.include_router(reviews.router)
app.include_router(public.router)
app.include_router(impact.router)
app.include_router(audit.router)
app.include_router(reviewers.router)
app.include_router(dossier.router)
app.include_router(health_router)
app.include_router(metrics_router)


@app.get("/")
async def root():
    return {
        "name": "FECR-MISKIN v0.1 ULTRA",
        "version": "0.1.0-ultra",
        "env": ENV,
        "principle": "AI iyiliğin sahibi değil; iyiliğin önündeki sürtünmeyi azaltan emanetçi bir araçtır.",
        "invariants": 11,
        "observability": "structlog JSON + Prometheus /metrics + /health/live/ready/startup",
        "rate_limit": "global 60/min + granular 8/min per review/checks/impact",
        "endpoints": [
            "/api/v1/organizations",
            "/api/v1/organizations/{id}/partner-status",
            "/api/v1/snapshots",
            "/api/v1/needs",
            "/api/v1/needs/{id}/review",
            "/api/v1/needs/{id}/checks/{check_type}/{status}",
            "/api/v1/needs/public",
            "/api/v1/needs/{id}/dossier",
            "/api/v1/needs/{id}/export",
            "/api/v1/impact-events",
            "/api/v1/audit-logs/{entity_type}/{entity_id}",
            "/api/v1/reviewers",
            "/health", "/health/live", "/health/ready", "/health/startup", "/ready",
            "/metrics",
        ],
    }


@app.get("/health")
async def health():
    from .db import check_db_health
    db_ok = await check_db_health()
    return {
        "status": "ok" if db_ok else "degraded",
        "trust_layer": "deterministic",
        "ai": "none in v0.1",
        "db": "ok" if db_ok else "unreachable",
        "version": "0.1.0-ultra",
    }


@app.get("/ready")
async def ready():
    """K8s readiness probe — DB reachable mı?"""
    from .db import check_db_health
    db_ok = await check_db_health()
    if not db_ok:
        return JSONResponse(status_code=503, content={"status": "not_ready", "db": "unreachable"})
    return {"status": "ready", "db": "ok"}
