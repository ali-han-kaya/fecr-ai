"""Shared PostgreSQL ENUM types (D6).

Defined once, used by SQLAlchemy models and Pydantic schemas.
These mirror the PostgreSQL ENUM types created in alembic migration 0001.
"""
import enum


class NeedStatus(str, enum.Enum):
    SUBMITTED = "SUBMITTED"
    IN_REVIEW = "IN_REVIEW"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    ARCHIVED = "ARCHIVED"


class CheckType(str, enum.Enum):
    organization = "organization"
    source = "source"
    need = "need"
    amount = "amount"
    freshness = "freshness"


class CheckStatus(str, enum.Enum):
    pending = "pending"
    passed = "passed"
    failed = "failed"


class Decision(str, enum.Enum):
    approved = "approved"
    rejected = "rejected"
    modified = "modified"


class ActionType(str, enum.Enum):
    external_link_click = "external_link_click"
    donation_confirmed = "donation_confirmed"
    fulfillment_confirmed = "fulfillment_confirmed"


class SourceType(str, enum.Enum):
    organization_provided = "organization_provided"
    admin_provided = "admin_provided"
    system_generated = "system_generated"
