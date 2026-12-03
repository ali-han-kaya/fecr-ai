# syntax=docker/dockerfile:1
# FECR ULTRA — production-hardened multi-stage
# Stage 1 — builder
FROM python:3.12-slim AS builder
WORKDIR /build
# system deps for building (if needed, minimal)
COPY requirements.txt .
RUN pip install --no-cache-dir --no-compile --prefix=/install -r requirements.txt

# Stage 2 — runtime
FROM python:3.12-slim AS runtime
# non-root user (uid 10001 per production-docker skill)
RUN groupadd --gid 10001 appuser && \
    useradd --uid 10001 --gid appuser --shell /bin/false --create-home appuser
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
# copy deps from builder
COPY --from=builder /install /usr/local
# copy app — ownership set to non-root
COPY --chown=appuser:appuser . .
# ensure writable tmp for potential caches
RUN mkdir -p /app/tmp && chown appuser:appuser /app/tmp
USER 10001 # appuser uid 10001
EXPOSE 8000
# healthcheck uses python stdlib (no curl in slim? curl exists but python is distroless-safe)
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request, sys; urllib.request.urlopen('http://localhost:8000/health', timeout=4).read(); sys.exit(0)"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
