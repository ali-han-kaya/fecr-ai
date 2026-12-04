"""Dossier / Föy export — fichr/src/app/api/ideas/[id]/export uyarlaması.

GET /api/v1/needs/{need_id}/dossier
GET /api/v1/needs/{need_id}/export  (alias, aynı)

Fecr ihtiyacı için tam Türkçe markdown föy üretir:
- Başlık + meta (stage TR, kategori, is_demo, is_partner, created/updated)
- Fikir açıklaması
- AI Doğrulama (5 check + human reviews) + radar verisi
- Provenance (source_url, snapshot hash)
- Aksiyon / Impact (impact_events)
- Dose-friend: ink-friendly, URL'ler açık, kaynaklar listeli

Dosya adı: fichr slug mantığı Türkçe karakter haritası ile.
"""
import re
from datetime import datetime
from uuid import UUID
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..db import get_db
from ..models.need import Need
from ..models.organization import Organization, SourceSnapshot
from ..models.verification import VerificationCheck, HumanReview
from ..models.impact import ImpactEvent
from ..utils.errors import error_response, ErrorCode
from ..services.auth import OrgScope, get_org_scope

router = APIRouter(prefix="/api/v1/needs", tags=["dossier"])

STAGE_TR = {
    "SUBMITTED": "Gönderildi",
    "IN_REVIEW": "İncelemede",
    "VERIFIED": "Doğrulandı",
    "REJECTED": "Reddedildi",
    "EXPIRED": "Süresi Doldu",
    "ARCHIVED": "Arşivlendi",
}

def _format_date(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=None)
    # 30.08.2026 17:44
    return dt.strftime("%d.%m.%Y %H:%M")

def _slugify(title: str) -> str:
    tr_map = {
        "ş": "s", "Ş": "s", "ı": "i", "İ": "i",
        "ğ": "g", "Ğ": "g", "ü": "u", "Ü": "u",
        "ö": "o", "Ö": "o", "ç": "c", "Ç": "c",
    }
    slug = "".join(tr_map.get(ch, ch) for ch in title)
    slug = slug.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = slug.strip("-")
    slug = slug[:40].strip("-")
    return slug or "ihtiyac"

def _bullet_lines(stored: str) -> list[str]:
    return [line.strip("- ").strip() for line in stored.split("\n") if line.strip()]

@router.get("/{need_id}/dossier")
@router.get("/{need_id}/export")
async def get_dossier(
    need_id: UUID,
    db: AsyncSession = Depends(get_db),
    scope: OrgScope = Depends(get_org_scope),
):
    """Föy/export. Admin anahtarı + X-Organization-Id kapsamı zorunlu."""
    need = await db.get(Need, need_id)
    if need is None or need.organization_id != scope.organization_id:
        raise error_response(404, ErrorCode.NEED_NOT_FOUND, f"Need {need_id} not found")

    org = await db.get(Organization, need.organization_id)
    # snapshot
    snap = None
    if need.source_snapshot_id:
        snap = await db.get(SourceSnapshot, need.source_snapshot_id)

    # checks
    res = await db.execute(select(VerificationCheck).where(VerificationCheck.need_id == need_id).order_by(VerificationCheck.check_type))
    checks = list(res.scalars().all())

    # human reviews
    res2 = await db.execute(select(HumanReview).where(HumanReview.need_id == need_id).order_by(HumanReview.created_at.desc()))
    reviews = list(res2.scalars().all())

    # impact
    res3 = await db.execute(select(ImpactEvent).where(ImpactEvent.need_id == need_id).order_by(ImpactEvent.occurred_at.desc()))
    impacts = list(res3.scalars().all())

    # radar verisi: 5 check passed oranı 0-100
    # Her check passed=100, diğer 0 → ortalama
    radar = {}
    for c in checks:
        radar[c.check_type.value if hasattr(c.check_type, "value") else str(c.check_type)] = 100 if (c.status.value if hasattr(c.status, "value") else c.status) == "passed" else 0
    # 100-risk ters değil, direkt passed oranı

    stage_label = STAGE_TR.get(need.status.value if hasattr(need.status, "value") else str(need.status), str(need.status))

    lines: list[str] = []
    lines.append(f"# {need.title}")
    lines.append("")
    lines.append(f"> Aşama: {stage_label} · Kategori: {need.unit or '—'} · Demo: {'EVET' if need.is_demo else 'hayır'} · Partner: {'evet' if org and org.is_partner else 'hayır'}")
    lines.append(f"> Oluşturuldu: {_format_date(need.created_at)} · Güncellendi: {_format_date(need.updated_at)} · Kurum: {org.name if org else '—'}")
    lines.append(f"> Kaynak: {need.source_url} · Snapshot: {snap.content_hash[:12] if snap and snap.content_hash else '—'} · Hash: {snap.content_hash if snap else '—'}")
    lines.append("")

    lines.append("## İhtiyaç Açıklaması")
    lines.append("")
    lines.append(need.description)
    lines.append("")
    if need.quantity or need.unit or need.cost_estimate:
        lines.append(f"**Miktar:** {need.quantity or '—'} {need.unit or ''} · **Tahmini maliyet:** {need.cost_estimate or '—'} {need.currency or 'EUR'}")
        lines.append("")
    lines.append(f"**Talep ref:** `{need.requester_ref}`")
    lines.append("")

    lines.append("## Doğrulama (AI + Human)")
    lines.append("")
    if checks:
        # radar gibi tablo
        lines.append("| Kontrol | Durum |")
        lines.append("|---|---|")
        for c in checks:
            ct = c.check_type.value if hasattr(c.check_type, "value") else str(c.check_type)
            st = c.status.value if hasattr(c.status, "value") else str(c.status)
            lines.append(f"| {ct} | {st} |")
        lines.append("")
        # radar JSON
        lines.append(f"**Radar verisi (0-100, 100=passed):** `{radar}`")
        lines.append("")
    else:
        lines.append("_Henüz doğrulama kontrolü yok._")
        lines.append("")

    if reviews:
        lines.append("### İnsan İncelemeleri")
        lines.append("")
        for r in reviews:
            dec = r.decision.value if hasattr(r.decision, "value") else str(r.decision)
            lines.append(f"- **{dec}** — {r.comment} ({_format_date(r.created_at)}, reviewer {str(r.reviewer_id)[:8]})")
        lines.append("")
    else:
        lines.append("_Henüz insan incelemesi yok._")
        lines.append("")

    lines.append("## Provenance")
    lines.append("")
    lines.append(f"- Kurum: {org.name if org else '—'} (`{org.id if org else '—'}`)")
    lines.append(f"- Kurum kaynak URL: {org.source_url if org else '—'}")
    lines.append(f"- İhtiyaç kaynak türü: {need.source_type.value if hasattr(need.source_type,'value') else need.source_type}")
    lines.append(f"- İhtiyaç kaynak URL: {need.source_url}")
    if snap:
        lines.append(f"- Snapshot URL: {snap.url}")
        lines.append(f"- Snapshot hash: `{snap.content_hash}`")
        lines.append(f"- Snapshot durum: {snap.fetch_status} · {snap.fetch_error or '—'}")
    lines.append("")

    lines.append("## Etki (Impact)")
    lines.append("")
    if impacts:
        for ev in impacts:
            at = ev.action_type.value if hasattr(ev.action_type, "value") else str(ev.action_type)
            lines.append(f"- **{at}** — {ev.occurred_at.strftime('%d.%m.%Y %H:%M')} · verification `{str(ev.source_verification_id)[:8]}`")
            if ev.event_metadata:
                lines.append(f"  - meta: `{ev.event_metadata}`")
        lines.append("")
    else:
        lines.append("_Henüz etki kaydı yok (sadece VERIFIED ihtiyaçlarda oluşur)._")
        lines.append("")

    lines.append("---")
    lines.append("FECR-MISKIN v0.1 ULTRA ile hazırlandı — deterministik güven zinciri. Yapay zeka tavsiye vermez, sadece sürtünmeyi azaltır.")

    markdown = "\n".join(lines).strip() + "\n"
    filename = f"fecr-{_slugify(need.title)}.md"

    return {"markdown": markdown, "filename": filename, "radar": radar}
