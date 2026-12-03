from pydantic import BaseModel
from uuid import UUID
from datetime import datetime
from typing import Optional


class ImpactEventOut(BaseModel):
    id: UUID
    need_id: UUID
    action_type: str
    occurred_at: datetime
    source_verification_id: UUID
    event_metadata: Optional[dict] = None

    class Config:
        from_attributes = True
