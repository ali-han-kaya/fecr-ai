from pydantic import BaseModel
from uuid import UUID
from datetime import datetime
from typing import Optional, Literal


class VerificationCheckOut(BaseModel):
    id: UUID
    need_id: UUID
    check_type: str
    status: str
    details: Optional[dict] = None
    performed_by: Optional[UUID] = None
    performed_at: datetime

    class Config:
        from_attributes = True


class VerificationCheckUpdate(BaseModel):
    check_type: Literal["organization", "source", "need", "amount", "freshness"]
    status: Literal["pending", "passed", "failed"]
    details: Optional[dict] = None


class HumanReviewOut(BaseModel):
    id: UUID
    need_id: UUID
    reviewer_id: UUID
    decision: str
    comment: str
    created_at: datetime

    class Config:
        from_attributes = True
