# Demo seed - Invariant 9 ve 11 uyumlu
from sqlalchemy.ext.asyncio import AsyncSession
from ..models.organization import Organization
from ..models.need import Need
from .source import create_snapshot

async def seed_demo(db: AsyncSession):
    # Demo kurum - asla is_partner=true değil
    snap = await create_snapshot(db, "https://example.org/demo-org", "Demo Organization public page")
    org = Organization(name="DEMO - Berlin Hilfe Beispiel", source_url="https://example.org/demo-org", source_snapshot_id=snap.id, is_partner=False)
    db.add(org)
    await db.flush()

    demos = [
        {"title": "12 öğün ihtiyacı", "desc": "Neukölln bölgesinde 12 sıcak öğün, bugün 18:00'e kadar", "qty": 12, "unit": "öğün", "cost": 60, "ref": "DEMO-REQ-001"},
        {"title": "8 öğün ihtiyacı", "desc": "Mitte Logistikküche üzerinden 8 öğün", "qty": 8, "unit": "öğün", "cost": 40, "ref": "DEMO-REQ-002"},
        {"title": "Kaynak linki eksik örnek", "desc": "Bu kayıt source check fail için", "qty": 5, "unit": "öğün", "cost": None, "ref": "DEMO-REQ-003-FAIL"},
        {"title": "Tazeliği geçmiş örnek", "desc": "Dün için planlanmıştı, artık geçersiz", "qty": 10, "unit": "öğün", "cost": 50, "ref": "DEMO-REQ-004-EXPIRED"},
    ]
    for d in demos:
        need_snap = await create_snapshot(db, f"https://example.org/needs/{d['ref']}", d["desc"])
        n = Need(
            organization_id=org.id,
            title=d["title"],
            description=d["desc"],
            quantity=d["qty"],
            unit=d["unit"],
            cost_estimate=d["cost"],
            currency="EUR",
            source_type="organization_provided",
            source_url=f"https://example.org/needs/{d['ref']}",
            source_snapshot_id=need_snap.id,
            requester_ref=d["ref"],
            is_demo=True,
            status="SUBMITTED"
        )
        db.add(n)
    await db.commit()
    return org.id