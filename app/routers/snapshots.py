"""Snapshot router'ı — D2 hibrit. Admin auth gerekli."""
from fastapi import APIRouter, Depends
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_db
from ..schemas.snapshot import SnapshotOut, SnapshotCreateAuto, SnapshotCreateManual
from ..utils.source import create_snapshot
from ..utils.errors import error_response
from ..services.auth import get_admin


router = APIRouter(prefix="/api/v1/snapshots", tags=["snapshots"])


@router.post("", response_model=SnapshotOut, status_code=201)
async def create_snapshot_endpoint(
    body: dict,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_admin),
):
    """D2 hibrit: iki mod kabul eder.

    - {url} → auto-fetch
    - {url, raw_content} → manual

    Body'de raw_content varsa manual, yoksa auto.
    """
    if "raw_content" in body and body["raw_content"]:
        try:
            payload = SnapshotCreateManual.model_validate(body)
        except ValidationError as e:
            raise error_response(422, "VALIDATION_ERROR", "Invalid snapshot payload", {"errors": e.errors()})
    else:
        try:
            payload = SnapshotCreateAuto.model_validate(body)
        except ValidationError as e:
            raise error_response(422, "VALIDATION_ERROR", "Invalid snapshot payload", {"errors": e.errors()})
        payload = None  # will use auto path

    if "raw_content" in body and body["raw_content"]:
        # Manual mod
        snap = await create_snapshot(db, str(payload.url), payload.raw_content)
    else:
        # Auto-fetch mod
        snap = await create_snapshot(db, body["url"], None)

    return snap
