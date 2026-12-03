"""D2: Snapshot şemaları."""
from pydantic import BaseModel, Field, HttpUrl
from uuid import UUID
from datetime import datetime
from typing import Optional, Literal


class SnapshotCreateAuto(BaseModel):
    """Sadece URL — auto-fetch."""
    url: HttpUrl


class SnapshotCreateManual(BaseModel):
    """URL + raw_content — admin manuel yükler (D2 fallback)."""
    url: HttpUrl
    raw_content: str = Field(..., min_length=1, max_length=5_000_000)


SnapshotCreate = SnapshotCreateAuto | SnapshotCreateManual


class SnapshotOut(BaseModel):
    id: UUID
    url: str
    captured_at: datetime
    content_hash: str
    raw_content: Optional[str] = None
    fetch_status: Literal["auto_fetched", "manual", "auto_failed"]
    fetched_at: Optional[datetime] = None
    fetch_error: Optional[str] = None

    class Config:
        from_attributes = True
