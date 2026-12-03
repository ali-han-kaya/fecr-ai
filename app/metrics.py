"""Prometheus metrics — lightweight, no heavy OTEL yet."""
from fastapi import APIRouter, Response
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi import Request
import time

metrics_router = APIRouter(tags=["metrics"])

REQUEST_COUNT = Counter("fecr_requests_total", "Total requests", ["method","endpoint","status"])
REQUEST_DURATION = Histogram("fecr_request_duration_seconds", "Request duration", ["method","endpoint"])

class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        duration = time.perf_counter() - start
        endpoint = request.url.path
        # normalize dynamic ids to avoid cardinality explosion
        # e.g., /api/v1/needs/123 -> /api/v1/needs/{id}
        import re
        endpoint = re.sub(r"/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", "/{id}", endpoint)
        endpoint = re.sub(r"/[0-9a-fA-F-]{36}", "/{id}", endpoint)
        REQUEST_COUNT.labels(method=request.method, endpoint=endpoint, status=str(response.status_code)).inc()
        REQUEST_DURATION.labels(method=request.method, endpoint=endpoint).observe(duration)
        return response

@metrics_router.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
