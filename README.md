# FECR-MISKIN v0.1 ULTRA — Trust Layer First (Deterministik)

Berlin pilotu. AI yok. Deterministik güven zinciri. 11 invariant kodda enforce. **ULTRA hardening** ile production-ready.

> İlke: AI iyiliğin sahibi değil; iyiliğin önündeki sürtünmeyi azaltan emanetçi bir araçtır.

## ULTRA nedir? (Minimax üzerine optimizasyon)

Meta AI → Minimax → **ULTRA**:
- Minimax'ın tüm kazanımları korundu (enums, PII 4 pattern, idempotency, cursor pagination, snapshot hibrit, reviewer allow-list, freshness, D7 tek hata formatı).
- **Kritik bug düzeltildi**: `app/main.py:26` audit router import ediyordu ama dosya yoktu → `app/routers/audit.py` eklendi.
- Production hardening: security headers, rate limit (60/dk), Request-ID, DB health check, lifespan guard, pool tuning, CORS prod sıkılaştırma.
- PII allowlist: `BER-`, `TAFEL-`, `REQ-` kurum kodları false positive değil.
- Docker healthcheck, Dockerfile, .env.example, /ready endpoint eklendi.

## 11 Invariant

Kodda enforce — `app/services/state_machine.py`, `app/utils/pii.py`, `app/routers/*`:

1. PII minimization (requester_ref 3 regex)
2. Provenance (source_url + snapshot hash)
3. State machine deterministik (VERIFIED sadece human + tüm checks)
4-11. Demo isolation, idempotency, partner guard, freshness, vb. — bkz `FECR-MISKIN_v0.1_IMPLEMENTATION_SPEC.md`

## Çalıştırma

```bash
cp .env.example .env  # ADMIN_API_KEY değiştir
docker compose up -d --build
docker compose exec api alembic upgrade head
# veya local:
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

## API (ULTRA)

- `POST   /api/v1/organizations` (admin, X-Admin-Key)
- `PATCH  /api/v1/organizations/{id}/partner-status` (admin) — D3
- `POST   /api/v1/snapshots` (admin) — D2 hibrit auto/manual
- `POST   /api/v1/needs` (Idempotency-Key opsiyonel) — D8
- `GET    /api/v1/needs/{id}`
- `POST   /api/v1/needs/{id}/review` (reviewer, X-Reviewer-Id zorunlu) — D1, B1, B3
- `POST   /api/v1/needs/{id}/checks/{check_type}/{status}` (reviewer)
- `GET    /api/v1/needs/public?include_demo=false&limit=20&cursor=...` — D9, D10
- `POST   /api/v1/impact-events` (admin) — invariant 10
- `GET    /api/v1/audit-logs/{entity_type}/{entity_id}` (admin)
- `POST   /api/v1/reviewers` (admin) — D1
- `GET    /api/v1/reviewers` (admin)
- `GET    /health` + `GET /ready` (ULTRA)

Hata sözleşmesi: hedef `{"error_code", "message", "details"}`; v0.1'de HTTPException yolu `detail` altında sarılır — bkz spec §8.
Demo: `GET /public?include_demo=false` default. `is_demo=true` → UI'da DEMO DATA.

## Güvenlik

- Security headers: HSTS, X-Frame-Options DENY, CSP, X-Content-Type-Options
- Rate limit: 60/dk IP, 429 + Retry-After
- Admin key prod guard, CORS prod `*` yasak

## MVP (Fichr'den uyarlandı) — en küçük çalışır ürün

Fichr 65/100 verdi. Pazar kısmı karışık ama MVP iskeleti faydalı. Uyarladım:

- **MVP**: Web + API üzerinden dijital bağış. Bağışçı bağış yapar, ihtiyaç takip edilir, STK kaydolur. AI yok, sadece deterministik eşleşme + human review.
- **Kapsam**: 1-2 STK pilot (Berlin), basit rapor + şeffaflık grafiği. 11 invariant zaten şeffaflığı veriyor.
- **Hedef kitle**: 25-45 kentsel profesyonel, genç dijital nesil, KOBİ, STK. Bizim demo isolation buna hizmet eder.

## 30 / 60 / 90 Gün Yol Haritası (Fichr → Trust Layer)

**30 Gün — Temel**
- Teknik altyapı kur (bu ultra). `docker compose up` + `alembic upgrade head`
- 2-3 STK ile pilot anlaşma
- Basit eşleşme kuralı + human review testi
- Arayüz prototipi (public kart + DEMO etiketi)
- Ekip: 1 full-stack, 1 mobil, 1 DevOps (Fichr önerisi)

**60 Gün — Beta**
- Pilot + sınırlı kullanıcı ile beta. Feedback topla.
- Kurumsal portal basit sürüm
- İlk kampanya (kış yardımı) pilot
- İlk 1000 kullanıcı + GDPR metni
- Bizde ek: rate limit ve audit log ile şeffaflık göster

**90 Gün — Yayın**
- Resmi yayın + 5-10 yeni STK
- Eşleşme iyileştir (hala AI yok, kural tabanlı)
- İlk finans turu hazırlık (angel / kitle)
- Gelir testi: kurumsal bağış, üyelik

## Kaynak

- `FECR-MISKIN_v0.1_IMPLEMENTATION_SPEC.md`
- `ULTRA_CHANGELOG.md` (detay farklar, bug fix, hardening)
- Fichr AI analizi (65/100, 30 Ağu 2026) — pazar kısmı ayıklandı, MVP uyarlandı
