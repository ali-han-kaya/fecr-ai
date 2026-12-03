from pydantic import BaseModel
from uuid import UUID
from datetime import datetime
from typing import Optional


class AuditLogOut(BaseModel):
    id: UUID
    entity_type: str
    entity_id: UUID
    action: str
    actor_id: Optional[UUID] = None
    timestamp: datetime
    event_metadata: Optional[dict] = None

    class Config:
        from_attributes = True
