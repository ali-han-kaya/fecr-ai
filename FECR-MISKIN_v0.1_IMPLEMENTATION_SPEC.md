# FECR-MISKIN v0.1 ULTRA — Implementation Specification

**Sürüm:** `0.1.0-ultra`
**Durum:** Kanonik uygulama spec'i — `README.md` bu dosyaya işaret eder.
**Kapsam:** Berlin pilotu · deterministik güven katmanı · AI yok.
**Son güncelleme:** 2026-12-04

> İlke: AI iyiliğin sahibi değil; iyiliğin önündeki sürtünmeyi azaltan emanetçi bir araçtır.

Bu belge **kodda enforce edilen sözleşmeyi** tanımlar. Invariant'lar normatiftir: kod ile
belge çelişirse invariant kazanır ve kod düzeltilir. Uygulama noktaları dosya/satır olarak
verilmiştir. Numaralandırma bu belgeyle kanonikleşir; `app/routers/reviews.py:101` gibi
eski yorumlar aynı kuralı farklı numarayla anabilir.

---

## 1. Amaç ve kapsam

v0.1'in tek işi: bir yardım ihtiyacının **kaynağını, tazeliğini ve insan onayını**
deterministik biçimde kanıtlamak. Hiçbir adım olasılıksal değildir; "AI doğrulaması"
denen şey, 5 deterministik kontrolün insan tarafından işaretlenmesidir.

**Kapsam içi:** kurum kaydı, ihtiyaç kaydı, kaynak snapshot'ı (hibrit), 5 doğrulama
kontrolü, insan incelemesi, public doğrulanmış kart listesi, etki kaydı, audit log,
föy/export.

**Kapsam dışı (v0.1):** son kullanıcı hesapları, ödeme, eşleştirme motoru, AI çıkarımı,
çok dilli arayüz, GDPR silme/ihraç uçları (bkz. §14.1).

## 2. Aktörler ve kimlik

| Aktör | Kimlik | Yetki |
|---|---|---|
| Anonim | — | `POST /api/v1/needs`; public kart listesi |
| Admin | `X-Admin-Key` = `ADMIN_API_KEY` (+ okumada `X-Organization-Id`) | kurum, snapshot, reviewer, impact, audit; kurum/need/föy okuma |
| Reviewer | `X-Reviewer-Id` = aktif reviewer UUID | inceleme + kontrol güncelleme |
| Sistem | — | snapshot fetch, türetilmiş durum geçişleri |

Admin anahtarı tek ve paylaşımlı bir sırdır. `ENV=production` iken varsayılan
`admin-dev-key-change-me` değeriyle uygulama **açılmaz** (`RuntimeError`,
`app/main.py:41-45`).

## 3. Veri modeli

9 tablo, 6 PostgreSQL ENUM (`alembic/versions/0001_initial.py`):

| Tablo | Rol |
|---|---|
| `source_snapshots` | URL + SHA-256 içerik hash'i + fetch durumu |
| `organizations` | kurum + partner metadata |
| `needs` | ihtiyaç kaydı; durum makinesinin öznesi |
| `verification_checks` | 5 tip kontrol, `pending/passed/failed` |
| `human_reviews` | reviewer kararı (`approved/rejected/modified`) |
| `audit_logs` | yalnızca eklenen olay kaydı (v0.1'de zincir yok) |
| `impact_events` | doğrulanmış ihtiyaca bağlı etki kaydı |
| `reviewers` | reviewer allow-list |
| `idempotency_keys` | varsayılan 24 saatlik yanıt cache'i (`IDEMPOTENCY_TTL_HOURS`) |

ENUM'lar: `need_status`, `check_type`, `check_status`, `decision_type`, `action_type`,
`source_type`.

## 4. 11 Invariant

Numaralandırma ve test eşlemesi için kanonik liste README §11 Invariant'tır; bu tablo
davranış sözleşmesini tanımlar.

| # | Invariant | Uygulama | İhlalde/sonuçta gözlenen |
|---|---|---|---|
| 1 | PII minimization | `app/utils/pii.py`; `app/schemas/need.py:31-43`; savunma dalı `app/routers/needs.py:49-52` | **500** (`ValueError` serileştirme hatası); hedef 422 — bkz §14.2 |
| 2 | Provenance | `source_url` zorunlu; SHA-256 `content_hash`; `fetch_status` (`app/utils/source.py:21-81`) | `auto_failed` + URL hash'ine düşüş |
| 3 | Deterministik durum makinesi | `VALID_TRANSITIONS` + `can_transition`; tazelik dalı istisna (`app/services/state_machine.py:18-34`, `app/routers/reviews.py:28-40`) | `409 INVALID_STATE_TRANSITION`; tazelik dalı `409 NEED_EXPIRED` |
| 4 | Doğrulama bütünlüğü | `ensure_checks_exist` 5 tipi oluşturur; `all_checks_passed` en az 5 kaydın tamamının `passed` olduğunu denetler (`app/services/verification.py:16-34`) | `400 CHECKS_NOT_PASSED` |
| 5 | Tazelik | `is_fresh`, varsayılan 7 gün (`FRESHNESS_DAYS`); inceleme anında (`app/services/state_machine.py:37-43`, `app/routers/reviews.py:28-40`) | `409 NEED_EXPIRED` |
| 6 | İnsan kapısı | `VERIFIED` yalnız `review_need` + `decision=approved` içinde yazılır (`app/routers/reviews.py:100-116`) | `409 NOT_IN_REVIEWABLE_STATE` |
| 7 | Kaynak URL zorunlu | `HttpUrl` şeması; savunma dalı `app/routers/needs.py:45-47` | şema `422`; `400 SOURCE_URL_REQUIRED` dalı pratikte ulaşılamaz |
| 8 | Idempotency | 16–255 karakter; varsayılan 24 saat cache (`IDEMPOTENCY_TTL_HOURS`, `app/utils/idempotency.py`) | `400 IDEMPOTENCY_KEY_INVALID` |
| 9 | Demo izolasyonu | public sorgu varsayılan `is_demo=false` (`app/routers/public.py:34-40`) | demo kartları varsayılan görünmez |
| 10 | Etki kanıtı | yalnız `VERIFIED` ihtiyaç + aynı ihtiyaca ait `HumanReview` (`app/routers/impact.py:40-51`) | `400 NEED_NOT_VERIFIED`, `400 SOURCE_VERIFICATION_ID_INVALID` |
| 11 | Partner guard | `POST`'ta `is_partner` daima `false`; `PATCH`'te `is_partner=true` için doc zorunlu (`app/routers/organizations.py:30-37,73-78`) | `422 PARTNERSHIP_DOC_REQUIRED` |

**Kapsam notları.** (1) PII doğrulaması yalnız `requester_ref` alanını kapsar; dört
pattern vardır: e-posta, Alman telefonu, `Herr/Frau` + isim, iki kelimeli büyük harf
isim. `BER-`, `TAFEL-`, `REQ-`, `FECR-` önekleri kurum kodu sayılır ve isim pattern'i
atlanır; e-posta/telefon yine yakalanır. (2) Fetch başarısızsa içerik olarak URL
hash'lenir, `raw_content` boş kalır, `fetch_error` saklanır. (7) `source_url` şemada
zorunlu olduğu için eksik değer router'a ulaşmadan 422 üretir.

## 5. Durum makinesi

| Mevcut | Geçişler (`can_transition`) |
|---|---|
| `SUBMITTED` | `IN_REVIEW`, `EXPIRED` |
| `IN_REVIEW` | `VERIFIED`, `REJECTED` |
| `VERIFIED` | `ARCHIVED`, `EXPIRED` |
| `REJECTED` | — (terminal) |
| `EXPIRED` | — (terminal) |
| `ARCHIVED` | — (terminal) |

- `VERIFIED` yalnız `IN_REVIEW` durumundan türetilir; doğrudan yazılamaz
  (`is_verified_writable()` daima `False`).
- `modified` kararı durumu değiştirmez; kayıt `IN_REVIEW` durumunda kalır.
- Tazelik ihlali, inceleme anında `EXPIRED`'a geçiş üretir (`409 NEED_EXPIRED`).
- Tazelik dalı `can_transition` denetlemez; `IN_REVIEW`, `REJECTED` ve `ARCHIVED`
  dahil her durumdan `EXPIRED` yazabilir (`app/routers/reviews.py:28-40`).

## 6. Doğrulama akışı ve kontroller

Beş kontrol tipi (`app/models/enums.py`): `organization`, `source`, `need`, `amount`,
`freshness`.

1. `POST /api/v1/needs` → ihtiyaç `SUBMITTED`; 5 kontrol `pending` oluşturulur.
2. Reviewer kontrolleri işaretler: `POST /api/v1/needs/{id}/checks/{type}/{status}`.
3. Reviewer karar verir: `POST /api/v1/needs/{id}/review` (`approved`, `rejected`, `modified`).
4. `approved` + tüm kontroller `passed` → `VERIFIED`.
5. Föy/export her aşamada admin anahtarı + kurum kapsamıyla açıktır (ihtiyaç yoksa veya
   başka kuruma aitse 404); impact yalnız `VERIFIED` ihtiyaç + aynı ihtiyaca ait
   `HumanReview` ile yazılır. Public liste ucu canlıdır.

## 7. API sözleşmesi

| Metot | Yol | Kimlik | Amaç |
|---|---|---|---|
| `GET` | `/` | — | sürüm ve uç envanteri |
| `POST` | `/api/v1/organizations` | admin | kurum oluştur (partner daima `false`) |
| `PATCH` | `/api/v1/organizations/{id}/partner-status` | admin | partner durumu + doc URL |
| `GET` | `/api/v1/organizations/{id}` | admin + kurum kapsamı | kurum detayı |
| `POST` | `/api/v1/snapshots` | admin | hibrit snapshot (auto/manual) |
| `POST` | `/api/v1/needs` | — | ihtiyaç oluştur; opsiyonel `Idempotency-Key` |
| `GET` | `/api/v1/needs/{id}` | admin + kurum kapsamı | ihtiyaç detayı |
| `POST` | `/api/v1/needs/{id}/review` | reviewer | insan kararı |
| `POST` | `/api/v1/needs/{id}/checks/{type}/{status}` | reviewer | kontrol güncelle |
| `GET` | `/api/v1/needs/public` | — | doğrulanmış kartlar |
| `GET` | `/api/v1/needs/{id}/dossier` | admin + kurum kapsamı | Türkçe markdown föy |
| `GET` | `/api/v1/needs/{id}/export` | admin + kurum kapsamı | föy aliasesi |
| `POST` | `/api/v1/impact-events` | admin | etki kaydı |
| `GET` | `/api/v1/audit-logs/{entity_type}/{entity_id}` | admin | audit geçmişi |
| `POST` | `/api/v1/reviewers` | admin | reviewer oluştur |
| `GET` | `/api/v1/reviewers` | admin | reviewer listesi |
| `GET` | `/api/v1/reviewers/{id}` | admin | reviewer detayı |
| `PATCH` | `/api/v1/reviewers/{id}/deactivate` | admin | reviewer pasifleştir |
| `GET` | `/health`, `/health/live`, `/health/ready`, `/health/startup`, `/ready` | — | sağlık |
| `GET` | `/metrics` | — | Prometheus |

### 7.1 İstek gövdeleri ve alan sınırları

`POST /api/v1/needs` (`NeedCreate`):

| Alan | Tip | Kural |
|---|---|---|
| `organization_id` | UUID | zorunlu |
| `title` | string | 3–255 |
| `description` | string | 10–5000 |
| `quantity` | int | 1–1.000.000, opsiyonel |
| `unit` | string | ≤ 50, opsiyonel |
| `cost_estimate` | float | 0–1.000.000, opsiyonel |
| `currency` | string | ≤ 3, varsayılan `EUR` |
| `source_type` | string | varsayılan `organization_provided` (bkz §14.2) |
| `source_url` | HttpUrl | zorunlu |
| `source_snapshot_id` | UUID | opsiyonel |
| `requester_ref` | string | 3–120, PII içeremez |
| `is_demo` | bool | varsayılan `false` |

`POST /api/v1/organizations`: `name` 2–255, `source_url` HttpUrl.
`POST /api/v1/needs/{id}/review`: `decision` ∈ {`approved`,`rejected`,`modified`},
`comment` 5–2000.
`POST /api/v1/impact-events`: `need_id`, `action_type` ∈ {`external_link_click`,
`donation_confirmed`, `fulfillment_confirmed`}, `source_verification_id`, opsiyonel
`event_metadata`.

Public uçta sayfalama imleç tabanlıdır: `limit` varsayılan 20, üst sınır 100; imleç
`created_at|id` çiftinin URL-safe base64'üdür (padding atılır). Sözleşme budur; uç
canlıdır.

### 7.2 Yanıt gövdeleri

| Şema | Alanlar |
|---|---|
| `NeedOut` | `id, organization_id, title, description, quantity, unit, cost_estimate, currency, source_type, source_url, source_snapshot_id, requester_ref, is_demo, status, created_at, updated_at` |
| `PublicNeedCardsResponse` | `items[]` + `pagination {limit, next_cursor, has_more}` |
| `PublicNeedCard` | `id, title, description, quantity, unit, cost_estimate, currency, source_type, source_url, is_demo, provenance, verified_at, organization_name` |
| `provenance` | `source_type, source_url, source_snapshot_id, organization_id, organization_source_url, is_partner, is_demo, verified_at` |
| `OrganizationOut` | `id, name, is_partner, source_url, source_snapshot_id, partnership_doc_url, partner_since, created_at, updated_at` |
| `ReviewerOut` | `id, email, display_name, active, created_at, updated_at` |
| `ImpactEventOut` | `id, need_id, action_type, occurred_at, source_verification_id, event_metadata` |
| `AuditLogOut` | `id, entity_type, entity_id, action, actor_id, timestamp, event_metadata` |
| `SnapshotOut` | `id, url, captured_at, content_hash, raw_content, fetch_status, fetched_at, fetch_error` |
| `dossier` / `export` | `{markdown, filename, radar}` (radar: mevcut kontroller için 0 veya 100; kontrol yoksa `{}`) |
| kontrol güncelleme | `{need_id, check_type, status, performed_by}` |
| sağlık uçları | `{status, ...}`; `/health` ayrıca `db` ve `version` döner |

## 8. Hata sözleşmesi

Hedef gövde:

```json
{"error_code": "PII_DETECTED", "message": "requester_ref PII içeremez", "details": {}}
```

v0.1 gerçeği: `error_response()` bir `HTTPException` döndürür; FastAPI bunu
`{"detail": {...}}` altında serileştirir. 422 doğrulama handler'ı ve 500 handler'ı ise
düz zarf döndürür. Tek zarf v0.2 hedefidir; istemciler iki biçimi de karşılamalıdır.

Kimlik başlıkları `Header(...)` ile zorunlu tanımlandığı için **eksik** başlık 422
üretir; 401/403 yalnız başlık mevcut ama boş/geçersizken oluşur. Okuma uçlarında eksik
veya UUID olmayan `X-Organization-Id` de 422 üretir. `/{need_id:uuid}` dönüştürücüsü
geçersiz UUID'yi route'a sokmaz; yanıt Starlette'in çıplak 404'üdür (`{"detail": "Not Found"}`).

Başlıca kodlar (tam liste `app/utils/errors.py`):

| Kod | HTTP | Anlam |
|---|---|---|
| `PII_DETECTED` | 422 hedef | v0.1'de 500 — §14.2 |
| `SOURCE_URL_REQUIRED` | 400 | savunma dalı; şema zaten 422 verir |
| `ORG_NOT_FOUND` / `NEED_NOT_FOUND` | 404 | kayıt yok (kurum kapsamı dışı dahil) |
| `INVALID_STATE_TRANSITION` | 409 | geçiş tabloda yok |
| `NOT_IN_REVIEWABLE_STATE` | 409 | kayıt `IN_REVIEW` değil |
| `CHECKS_NOT_PASSED` | 400 | 5 kontrolün tamamı geçmedi |
| `NEED_EXPIRED` | 409 | varsayılan 7 günü (`FRESHNESS_DAYS`) aşmış |
| `IDEMPOTENCY_KEY_INVALID` | 400 | anahtar biçimi hatalı |
| `PARTNERSHIP_DOC_REQUIRED` | 422 | `is_partner=true` için doc yok |
| `SOURCE_VERIFICATION_ID_INVALID` | 400 | impact referansı bu ihtiyaca ait değil |
| `ADMIN_KEY_INVALID` | 403 | admin anahtarı yanlış (eksik header 422) |
| `REVIEWER_ID_MISSING` / `_INVALID` / `_NOT_FOUND` | 401 | boş/geçersiz/pasif reviewer (başlık hiç yoksa 422); admin uçlarında `REVIEWER_NOT_FOUND` ayrıca 404 |
| `INVALID_CHECK_TYPE` / `INVALID_CHECK_STATUS` | 400 | kontrol enum'u geçersiz |
| `REVIEWER_ALREADY_EXISTS` | 409 | e-posta zaten kayıtlı |
| `RATE_LIMITED` | 429 | limit aşıldı (`Retry-After`) |
| `INTERNAL_ERROR` | 500 | beklenmeyen hata |
| `VALIDATION_ERROR` | 422 | şema doğrulaması |

## 9. Idempotency semantiği

- Başlık: `Idempotency-Key`, opsiyonel; yalnız `POST /api/v1/needs` okur.
- Biçim: 16–255 karakter; alfanümerik (`str.isalnum()`, Unicode dahil) veya `-`/`_`.
- Davranış: aynı anahtar varsayılan 24 saat (`IDEMPOTENCY_TTL_HOURS`) içinde tekrar gelirse
  orijinal yanıt gövdesi ve durum kodu döner; yeni kayıt oluşmaz.
- Kapsam: sorgu `(key, endpoint)` üzerinden yapılır; v0.1'de bu başlığı okuyan tek uç
  `POST /api/v1/needs` olduğu için etkide globaldir. PK yalnız `key` alanıdır. Bkz. §14.2.

## 10. Snapshot ve provenance modeli

- **Auto:** `httpx`, varsayılan 10 sn timeout (`SNAPSHOT_FETCH_TIMEOUT`),
  `follow_redirects=True`, içerik `SNAPSHOT_MAX_BYTES` (varsayılan 5 MB) ile kesilir,
  SHA-256 hesaplanır.
- **Manual:** admin `POST /api/v1/snapshots` ile `raw_content` sağlar; hash yine
  hesaplanır.
- **Auto-failed:** içerik olarak URL hash'lenir, `raw_content` boş kalır, `fetch_error`
  saklanır.
- `source_snapshots` tablosu kurum ve ihtiyaç kayıtları için ortak provenance deposudur.
- `fetch_status` değerleri: `auto_fetched`, `manual`, `auto_failed`.

## 11. Konfigürasyon

Etkili değişkenler:

| Değişken | Varsayılan | Etki |
|---|---|---|
| `ENV` | `development` | prod guard'ları |
| `DATABASE_URL` | `postgresql+asyncpg://fecr:fecr@localhost:5432/fecr` | DB bağlantısı |
| `ADMIN_API_KEY` | `admin-dev-key-change-me` | admin kimliği |
| `CORS_ALLOW_ORIGINS` | dev `*`, prod placeholder | CORS |
| `SNAPSHOT_FETCH_TIMEOUT` / `SNAPSHOT_MAX_BYTES` | 10 / 5242880 | auto-fetch süresi / boyutu |
| `FRESHNESS_DAYS` | 7 | tazelik eşiği (gün) |
| `IDEMPOTENCY_TTL_HOURS` | 24 | idempotency TTL (saat) |
| `DEFAULT_PAGE_LIMIT` / `MAX_PAGE_LIMIT` | 20 / 100 | sayfalama |
| `RATE_LIMIT_ENABLED` / `RATE_LIMIT_REQUESTS_PER_MINUTE` | `true` / 60 | rate limit |
| `LOG_LEVEL` | `INFO` | log seviyesi |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | `fecr` | compose DB |

Yukarıdaki değişkenlerin tamamı etkilidir. Kullanılmayan eski `API_KEY` değişkeni
kaldırılmıştır; kimlik yalnız `ADMIN_API_KEY` ile taşınır.

## 12. Güvenlik modeli

- **Kimlik:** admin ve reviewer kimlikleri yalnız header ile taşınır; oturum veya imza
  yoktur. `GET` kurum/need/föy uçları `X-Admin-Key` + `X-Organization-Id` ister; yol veya
  kayıt başka kuruma aitse 404 döner. Admin anahtarı global tek sırdır;
  `X-Organization-Id` tenant kimliği değil, okuma kapsamı tutarlılık denetimidir.
- **Rate limit:** 60/dk/IP (`/health`, `/health/*`, `/ready` ve `/` hariç) + inceleme, kontrol ve impact
  uçlarında 8/dk. Limit süreç-içidir; çoklu worker'da paylaşılmaz.
- **Başlıklar:** HSTS, `X-Frame-Options: DENY`, API uçlarında `CSP: default-src 'none'; frame-ancestors 'none'`,
  `/docs` (ve `/docs/*`) için Swagger UI CDN'ine izin veren ayrı CSP, `X-Content-Type-Options: nosniff`,
  `Referrer-Policy`, `Permissions-Policy`.
- **CORS:** geliştirmede `*`; prod'da `*` yasak ve placeholder origin'e düşülür.
- **Prod guard:** varsayılan admin anahtarıyla açılış engellenir. Açılışta DB şeması da
  doğrulanır; Alembic head veya zorunlu tablolar eksikse prod'da süreç açılmaz.
- **Metrik ucu:** `/metrics` v0.1'de kimliksizdir.

## 13. Gözlemlenebilirlik

- `/health` — DB ping'i; DB yokken **200** ve `{"status": "degraded"}` döner.
- `/health/live` — süreç canlılığı; bağımlılık yok.
- `/health/ready` ve `/ready` — DB erişilebilirliği; DB yoksa **503**.
- `/health/startup` — bootstrap tamamlandı mı: DB erişimi + Alembic head + zorunlu tablolar
  kontrolü başarılıysa **200**, değilse **503**. Prod'da başarısız kontrol açılışı durdurur.
- `/metrics` — Prometheus sayacı ve istek süresi histogramı; dinamik UUID'ler
  normalize edilir.

Canlılık kontrolü gerekiyorsa `/ready` kullanılmalıdır; `/health` yalnızca bilgi
amaçlıdır. Dockerfile ve compose (dev/prod) API healthcheck'leri `/ready` kullanır.

## 14. Sınırlar ve bilinen hatalar

### 14.1 Kapsam dışı (bilinçli)

- Son kullanıcı hesapları, ödeme, eşleştirme motoru, AI çıkarımı, çok dilli arayüz.
- GDPR silme/ihraç uçları: denek bazında `DELETE`/`export` yoktur; saklama süresi
  politikası uygulanmaz. Berlin pilotu öncesi gereklidir.
- Audit log hash zinciri ve değiştirilemezlik garantisi.
- Yatay ölçek için paylaşımlı rate limit (Redis) ve kimlik doğrulamalı `/metrics`.

### 14.2 Bilinen hatalar ve sertleştirme eksikleri

- **PII reddi 500 döner.** `app/schemas/need.py:31-43` `ValueError` fırlatır; 422 handler'ı
  `exc.errors()` içindeki `ValueError` nesnesini JSON'a yazamaz
  (`TypeError: Object of type ValueError is not JSON serializable`) ve istek 500 olur.
  Router'daki `PII_DETECTED` dalı bu nedenle ulaşılamaz. Hedef 422.
- **`source_snapshot_id` doğrulanmaz.** İstemci var olmayan bir UUID gönderirse FK
  ihlali 500 üretir; `SourceSnapshot` tablosunda `organization_id` yoktur.
- **`source_type` serbest `str`'dir.** Geçersiz değer 500 üretir; ayrıcalıklı değerler
  (`admin_provided`, `system_generated`) istemci tarafından gönderilebilir.
- **Idempotency anahtarı etkide globaldir.** PK yalnız `key` alanıdır ve sorgu
  `(key, endpoint)` üzerinden yapılır; v0.1'de başlığı okuyan tek uç `POST /api/v1/needs`
  olduğu için aynı anahtar başka bir organizasyon adına gönderilirse ilk yanıt gövdesi
  döner.
- **PII yalnız `requester_ref`'te denetlenir.** `title` ve `description` serbest
  metindir; ihtiyaç detayında ve föyde döner.
- **Test kapsamı kısmi.** HTTP sözleşme testleri sağlık/metrik uçları ile okuma
  auth/kapsam yollarını kapsar; gerçek DB fixture'ı ve yazma uçlarının (reviews, impact)
  HTTP testleri yoktur.
- **Rate limit süreç-içidir.** Çoklu worker'da paylaşılmaz; `X-Forwarded-For` koşulsuz
  güvenilir.
- **`/metrics` kimliksizdir.**
- **Kontrol hata kodu ters.** `app/routers/reviews.py:159-161` geçersiz `status`
  için `INVALID_CHECK_TYPE`, geçersiz `check_type` için `INVALID_CHECK_STATUS`
  döndürür (ters ternary).

## 15. Değişiklik politikası

- Invariant değişikliği **major** sürüm gerektirir.
- Her invariant için en az bir kod yolu ve bir test bulunmalıdır.
- Spec ve kod aynı commit'te güncellenir; spec geriye dönük sessizce değiştirilmez.
- §14.2'deki bir hata düzeltildiğinde satır bu bölümden çıkarılır ve ilgili invariant
  satırı güncellenir.

## 16. Referanslar

- `README.md` — ürün özeti ve hızlı başlangıç
- `ULTRA_CHANGELOG.md` — hardening değişiklikleri
- `DEVIR.md` — devir kaydı
- `alembic/versions/0001_initial.py` — şema
- `app/services/state_machine.py` — durum makinesi
- `app/utils/pii.py` — PII pattern'leri
- `app/utils/errors.py` — hata kodları
