# ULTRA CHANGELOG — Minimax → ULTRA (2026-08-30)

## Temel
- Base: `fecr-ai-review.zip` (minimax) korunarak kopyalandı, __MACOSX temizlendi.
- Yeni klasör: `fecrprogress/fecr-ai-ultra`

## Kritik Fix
- **app/routers/audit.py YENİ** — main.py `from .routers import audit` ediyordu ama dosya yoktu. ImportError → app ayağa kalkmıyordu. ULTRA'da eklendi: `GET /api/v1/audit-logs/{entity_type}/{entity_id}` admin auth + limit, 6 entity type desteği.

## Config Hardening (`app/config.py`)
- IS_PROD, LOG_LEVEL, RATE_LIMIT, SNAPSHOT_ALLOWED_SCHEMES eklendi.
- Prod CORS `*` yasak, ADMIN_API_KEY default guard, warnings.

## DB (`app/db.py`)
- pool_pre_ping, pool_size/overflow/recycle, check_db_health() eklendi.
- get_db finally close.

## Middleware (`app/middleware/security.py` YENİ)
- SecurityHeadersMiddleware: HSTS, X-Frame-Options DENY, CSP, X-Request-Id, Cache-Control no-store
- RateLimitMiddleware: sliding window 60/dk IP, X-Forwarded-For desteği, 429

## Main (`app/main.py`)
- lifespan: prod key guard + engine dispose
- Middleware sırası: RateLimit > Security > CORS
- exception_handler: 422'de request_id echo + 500 handler eklendi
- /health DB ping (ok/degraded) + /ready 503 probe
- version 0.1.0-ultra

## PII (`app/utils/pii.py`)
- Allowlist: BER-/TAFEL-/REQ-/FECR- içerenler için isim pattern false positive engeli, ama email/phone hala yakalanır. Herr/Frau titular hala 422.

## Docker & Env
- requirements.txt: + email-validator, pydantic-settings, python-multipart
- Dockerfile YENİ (non-root ready, pip cache off)
- docker-compose.yml: db healthcheck, api build + healthcheck, env_file .env, depends_on healthy
- .env.example + .env YENİ
- README ULTRA'ya güncellendi

## Korunan Minimax Kazanımları (değiştirilmedi)
- enums.py 6 PG ENUM, reviewer/idempotency modeller, organization partner metadata, snapshot fetch_status, state_machine is_fresh, verification ensure_checks, D7 tek hata, D8 idempotency, D9 cursor, D2 hibrit fetch.

## Doğrulama
- `python -m py_compile` tüm dosyalar OK
- `alembic upgrade head --sql` dry-run OK (pgvector gerekmez offline)
- main import: `from app.main import app` OK (audit fix sonrası)
