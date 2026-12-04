# FECR-MISKIN v0.1 ULTRA — Trust Layer First (Deterministik)

Berlin pilotu. AI yok. Deterministik güven zinciri. 11 invariant kodda enforce. **ULTRA hardening** ile production-ready.

> İlke: AI iyiliğin sahibi değil; iyiliğin önündeki sürtünmeyi azaltan emanetçi bir araçtır.

## ULTRA nedir? (Minimax üzerine optimizasyon)

Meta AI → Minimax → **ULTRA**:
- Minimax'ın tüm kazanımları korundu (enums, PII 4 pattern, idempotency, cursor pagination, snapshot hibrit, reviewer allow-list, freshness, D7 tek hata formatı).
- **Kritik bug düzeltildi**: `app/main.py:26` audit router import ediyordu ama dosya yoktu → `app/routers/audit.py` eklendi.
- Production hardening: security headers, rate limit (60/dk), Request-ID, DB health check, lifespan guard, pool tuning, CORS prod sıkılaştırma.
- PII allowlist: `BER-`, `TAFEL-`, `REQ-` kurum kodları false positive değil.
- Dockerfile + compose (dev/prod) healthcheck'leri readiness için `/ready` kullanır; `.env.example` eklendi.

## 11 Invariant

Kanonik numaralandırma — kodla birebir. Ayrıntılı davranış sözleşmesi:
`FECR-MISKIN_v0.1_IMPLEMENTATION_SPEC.md` §4. Tablodaki testlerin tamamı
`tests/test_invariants.py` içinde.

| # | Invariant | Kod (dosya:satır) | Doğrulayan test |
|---|---|---|---|
| 1 | PII minimization | `app/utils/pii.py:38-68`; `app/schemas/need.py:31-43`; `app/routers/needs.py:49-52` | `test_invariant_01_pii_minimization` |
| 2 | Provenance | `app/utils/source.py:21-22,41-81`; `app/schemas/need.py:26` | `test_invariant_02_provenance` |
| 3 | Deterministik durum makinesi | `app/services/state_machine.py:18-34,47-49` | `test_invariant_03_state_machine` |
| 4 | Doğrulama bütünlüğü | `app/services/verification.py:16-34` | `test_invariant_04_verification_integrity` |
| 5 | Tazelik | `app/services/state_machine.py:37-43`; `app/routers/reviews.py:28-40` | `test_invariant_05_freshness` |
| 6 | İnsan kapısı | `app/routers/reviews.py:100-116`; `app/services/state_machine.py:47-49` | `test_invariant_06_human_gate` |
| 7 | Kaynak URL zorunlu | `app/schemas/need.py:26`; `app/routers/needs.py:45-47` | `test_invariant_07_source_url_required` |
| 8 | Idempotency | `app/utils/idempotency.py:14-59` | `test_invariant_08_idempotency` |
| 9 | Demo izolasyonu | `app/routers/public.py:23,33-40` | `test_invariant_09_demo_isolation` |
| 10 | Etki kanıtı | `app/routers/impact.py:40-51` | `test_invariant_10_impact_evidence` |
| 11 | Partner guard | `app/schemas/organization.py:8-12`; `app/routers/organizations.py:24-37,73-78` | `test_invariant_11_partner_guard` |

`KAPSAMLI_KONTROL_RAPORU_2026-08-30.md` §2 tarihsel numaralandırmadır; kanonik liste bu tablodur.

## Kurulum ve doğrulama

### Gereksinimler

- **Docker + Docker Compose** (v2.20+; `--wait` kullanılır)
- Hibrit yol için **Python 3.12** (Dockerfile `python:3.12-slim` ile aynı)
- **Postgres 16 + pgvector**: `pgvector/pgvector:pg16`; `alembic/versions/0001_initial.py:28-29`
  `pgcrypto` ve `vector` uzantılarını açar.
- Portlar: API **8000**, Postgres **5432** (host → container).

### 1. Ortak hazırlık

```bash
cp .env.example .env
# ADMIN_API_KEY'i değiştir. POSTGRES_* varsayılanlarını değiştirirsen
# docker-compose.yml içindeki DATABASE_URL'i de güncelle.
```

> 2. ve 3. adımlar alternatiftir; ortamınıza göre yalnız birini uygulayın.

### 2. Tam Docker yolu

```bash
docker compose up -d --wait db
docker compose run --rm --build api alembic upgrade head
docker compose up -d --wait
docker compose ps
```

API yalnız migration tamamlandıktan sonra ayağa kalkar.

### 3. Hibrit yerel yol (yalnız DB container, API host'ta)

```bash
# .env Bölüm 1'de hazır; DATABASE_URL varsayılanı localhost:5432/fecr
docker compose up -d --wait db  # yalnız Postgres 16 + pgvector
docker compose ps db

python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt -r requirements-dev.txt

alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

`requirements-dev.txt` test/lint araçlarını (pytest, ruff, bandit) ekler. `.env` içindeki
`DATABASE_URL` host'tan `localhost:5432/fecr`'e bakmalıdır; `POSTGRES_*` değiştiyse kullanıcı/şifre/db
adını orada da güncelle. Tam Docker yolunda compose `DATABASE_URL`'i `db:5432` olarak override eder;
`POSTGRES_*` değişirse compose içindeki URL'yi de güncelle. `FRESHNESS_DAYS` (gün),
`IDEMPOTENCY_TTL_HOURS` (saat), `SNAPSHOT_FETCH_TIMEOUT` (sn) ve `SNAPSHOT_MAX_BYTES` (bayt)
`.env`'den okunur; varsayılanlar 7 / 24 / 10 / 5242880.

### 4. Doğrulama

```bash
# DB açıkken:
curl -fsS http://localhost:8000/ready
# 200 {"status":"ready","db":"ok"}

curl -fsS http://localhost:8000/docs | grep -q 'SwaggerUIBundle' && echo 'docs ok'
# docs ok (CSP /docs için Swagger CDN'ine izin verir)

curl -fsS http://localhost:8000/openapi.json | grep -q '"openapi"' && echo 'openapi ok'
# openapi ok

curl -fsS http://localhost:8000/health
# 200 {"status":"ok","db":"ok",...}
```

> **`/health` ile `/ready` farkı:** `/health` DB kapalıyken bile **HTTP 200** döner; gövdede
> `"status":"degraded"`, `"db":"unreachable"` görünür. DB readiness için `/ready`
> (veya `/health/ready`) kullan: DB yoksa **503** döner. `/health/live` dependency'siz 200'dür.
> Dockerfile ve iki compose dosyasındaki API healthcheck'i `/ready` kullanır; `/health` yalnız
> bilgi amaçlıdır.
>
> Üretimde (`ENV=production`) açılışta şema kapısı çalışır: Alembic sürümü head'de değilse veya
> zorunlu tablo eksikse süreç açılmaz. Geliştirmede hata loglanır; API açılır ve
> `/health/startup` **503** döner.

DB'yi kapatıp bunu doğrulamak için:

```bash
docker compose stop db
curl -s -o /dev/null -w '/health %{http_code}\n' http://localhost:8000/health  # 200
curl -s -o /dev/null -w '/ready %{http_code}\n' http://localhost:8000/ready    # 503
docker compose start db
```

## API (ULTRA)

- `POST   /api/v1/organizations` (admin, X-Admin-Key)
- `PATCH  /api/v1/organizations/{id}/partner-status` (admin) — D3
- `GET    /api/v1/organizations/{id}` (admin + X-Organization-Id)
- `POST   /api/v1/snapshots` (admin) — D2 hibrit auto/manual
- `POST   /api/v1/needs` (Idempotency-Key opsiyonel) — D8
- `GET    /api/v1/needs/{id}` (admin + X-Organization-Id)
- `POST   /api/v1/needs/{id}/review` (reviewer, X-Reviewer-Id zorunlu) — D1, B1, B3
- `POST   /api/v1/needs/{id}/checks/{check_type}/{status}` (reviewer)
- `GET    /api/v1/needs/public?include_demo=false&limit=20&cursor=...` — D9, D10 (kimliksiz)
- `GET    /api/v1/needs/{id}/dossier` + `/export` (admin + X-Organization-Id)
- `POST   /api/v1/impact-events` (admin) — invariant 10
- `GET    /api/v1/audit-logs/{entity_type}/{entity_id}` (admin)
- `POST   /api/v1/reviewers` (admin) — D1
- `GET    /api/v1/reviewers` (admin)
- `GET    /health` + `GET /ready` (ULTRA)

Okuma kapsamı: kurum, ihtiyaç ve föy uçları `X-Admin-Key` **ve** `X-Organization-Id`
ister; yol veya kayıt başka kuruma aitse **404** döner (varlık sızdırılmaz). Admin
anahtarı tektir ve globaldir; `X-Organization-Id` tenant kimliği değil, okuma kapsamı
tutarlılık denetimidir.

```bash
export ADMIN_API_KEY="<admin-anahtari>"
export ORG_ID="<organizasyon-uuid>"
export NEED_ID="<ihtiyac-uuid>"
curl -fsS "http://localhost:8000/api/v1/needs/public?limit=5"
curl -fsS -H "X-Admin-Key: $ADMIN_API_KEY" -H "X-Organization-Id: $ORG_ID" \
  "http://localhost:8000/api/v1/needs/$NEED_ID"
```

Hata sözleşmesi: hedef `{"error_code", "message", "details"}`; v0.1'de HTTPException yolu `detail` altında sarılır — bkz spec §8.
Demo: `GET /public?include_demo=false` default. `is_demo=true` → UI'da DEMO DATA.

## Güvenlik

- Security headers: HSTS, X-Frame-Options DENY, CSP (API'de `default-src 'none'`; `/docs` için Swagger CDN istisnası), X-Content-Type-Options
- Rate limit: 60/dk IP (`/health*`, `/ready`, `/` hariç), 429 + Retry-After
- Admin key prod guard, CORS prod `*` yasak
- Okuma kapsamı: `X-Admin-Key` + `X-Organization-Id`; kurum dışı kayıt 404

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
