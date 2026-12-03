"""D1: Reviewer şemaları."""
from pydantic import BaseModel, EmailStr, Field
from uuid import UUID
from datetime import datetime


class ReviewerCreate(BaseModel):
    email: EmailStr
    display_name: str = Field(..., min_length=2, max_length=255)


class ReviewerOut(BaseModel):
    id: UUID
    email: str
    display_name: str
    active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
