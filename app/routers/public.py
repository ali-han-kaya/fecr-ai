"""Public router — D9 (pagination), D10 (verified_at), Invariant 9 (demo isolation), Invariant 7 (provenance).

Sadece VERIFIED status döner. Demo data include_demo=true ile gelir.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..db import get_db
from ..models.need import Need
from ..models.organization import Organization
from ..models.verification import HumanReview
from ..models.enums import NeedStatus, Decision
from ..schemas.need import PublicNeedCard, PublicNeedCardsResponse
from ..config import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT
from ..utils.pagination import encode_cursor, decode_cursor


router = APIRouter(prefix="/api/v1/needs", tags=["public"])


@router.get("/public", response_model=PublicNeedCardsResponse)
async def public_needs(
    include_demo: bool = Query(False, description="Demo data izolasyonu - invariant 9"),
    limit: int = Query(DEFAULT_PAGE_LIMIT, ge=1, le=MAX_PAGE_LIMIT, description="D9: cursor-based"),
    cursor: str | None = Query(None, description="D9: base64 cursor (created_at|id)"),
    db: AsyncSession = Depends(get_db),
):
    """Sadece VERIFIED needs. D9 cursor pagination, Invariant 9 demo isolation.

    provenance: source_type, source_url, source_snapshot_id, organization_id,
    organization_source_url, is_partner, is_demo, verified_at.
    """
    # Base query: only VERIFIED, no demo (unless include_demo=true)
    base_query = (
        select(Need, Organization)
        .join(Organization, Need.organization_id == Organization.id)
        .where(Need.status == NeedStatus.VERIFIED)
    )
    if not include_demo:
        base_query = base_query.where(Need.is_demo.is_(False))

    # D9: Cursor-based pagination (created_at DESC, id DESC)
    if cursor:
        decoded = decode_cursor(cursor)
        if decoded is None:
            return PublicNeedCardsResponse(items=[], pagination={"limit": limit, "next_cursor": None, "has_more": False})
        cursor_dt, cursor_id = decoded
        base_query = base_query.where(
            (Need.created_at < cursor_dt) |
            ((Need.created_at == cursor_dt) & (Need.id < cursor_id))
        )

    # limit+1: has_more tespiti için
    query = base_query.order_by(Need.created_at.desc(), Need.id.desc()).limit(limit + 1)
    result = await db.execute(query)
    rows = list(result.all())

    has_more = len(rows) > limit
    rows = rows[:limit]

    # Provenance ve verified_at (D10) için toplu sorgu
    cards = []
    for need, org in rows:
        rev_q = await db.execute(
            select(HumanReview)
            .where(
                HumanReview.need_id == need.id,
                HumanReview.decision == Decision.approved,
            )
            .order_by(HumanReview.created_at.desc())
        )
        rev = rev_q.scalars().first()
        verified_at = rev.created_at if rev else None

        provenance = {
            "source_type": need.source_type.value if hasattr(need.source_type, "value") else need.source_type,
            "source_url": need.source_url,
            "source_snapshot_id": str(need.source_snapshot_id) if need.source_snapshot_id else None,
            "organization_id": str(org.id),
            "organization_source_url": org.source_url,
            "is_partner": org.is_partner,
            "is_demo": need.is_demo,
            "verified_at": verified_at.isoformat() if verified_at else None,
        }
        cards.append(PublicNeedCard(
            id=need.id,
            title=need.title,
            description=need.description,
            quantity=need.quantity,
            unit=need.unit,
            cost_estimate=float(need.cost_estimate) if need.cost_estimate else None,
            currency=need.currency,
            source_type=provenance["source_type"],
            source_url=need.source_url,
            is_demo=need.is_demo,
            provenance=provenance,
            verified_at=verified_at,
            organization_name=org.name,
        ))

    next_cursor = None
    if has_more and rows:
        last_need = rows[-1][0]
        next_cursor = encode_cursor(last_need.created_at, last_need.id)

    return PublicNeedCardsResponse(
        items=cards,
        pagination={
            "limit": limit,
            "next_cursor": next_cursor,
            "has_more": has_more,
        },
    )
