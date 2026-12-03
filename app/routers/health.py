"""Extended health checks — /health/live /health/ready /health/startup."""
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from ..db import check_db_health
import time

router = APIRouter(prefix="/health", tags=["health"])

_startup_ts = time.time()
_startup_complete = False

def mark_startup_complete():
    global _startup_complete
    _startup_complete = True

@router.get("/live")
async def live():
    """Liveness — process alive, no deps."""
    return {"status": "ok", "probe": "live", "uptime_s": round(time.time() - _startup_ts, 2)}

@router.get("/ready")
async def ready_check():
    """Readiness — checks DB."""
    db_ok = await check_db_health()
    if not db_ok:
        return JSONResponse(status_code=503, content={"status": "not_ready", "probe": "ready", "db": "unreachable"})
    return {"status": "ready", "probe": "ready", "db": "ok", "uptime_s": round(time.time() - _startup_ts, 2)}

@router.get("/startup")
async def startup():
    """Startup — has bootstrap completed?"""
    if not _startup_complete:
        return JSONResponse(status_code=503, content={"status": "starting", "probe": "startup"})
    return {"status": "started", "probe": "startup"}
