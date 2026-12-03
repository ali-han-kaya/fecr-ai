"""D7: Standardize hata yanıtları.

Tüm hatalar aynı JSON formatında:
{
    "error_code": "PII_DETECTED",
    "message": "requester_ref PII içeremez",
    "details": {...}  # opsiyonel
}

HTTP kodları:
- 400 bad input (genel)
- 401 missing/invalid auth
- 403 forbidden (auth var ama yetkisiz)
- 404 not found
- 409 invalid state transition (D7)
- 422 validation/PII
- 500 server error
"""
from fastapi import HTTPException
from typing import Any


def error_response(
    status_code: int,
    error_code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> HTTPException:
    """Standardize edilmiş HTTPException üretir."""
    body = {"error_code": error_code, "message": message}
    if details is not None:
        body["details"] = details
    return HTTPException(status_code=status_code, detail=body)


# Yaygın error_code'lar — ULTRA: RATE_LIMITED ve INTERNAL_ERROR eklendi
class ErrorCode:
    PII_DETECTED = "PII_DETECTED"
    SOURCE_URL_REQUIRED = "SOURCE_URL_REQUIRED"
    ORG_NOT_FOUND = "ORG_NOT_FOUND"
    NEED_NOT_FOUND = "NEED_NOT_FOUND"
    REVIEWER_ID_MISSING = "REVIEWER_ID_MISSING"
    REVIEWER_ID_INVALID = "REVIEWER_ID_INVALID"
    REVIEWER_NOT_FOUND = "REVIEWER_NOT_FOUND"
    REVIEWER_INACTIVE = "REVIEWER_INACTIVE"
    ADMIN_KEY_INVALID = "ADMIN_KEY_INVALID"
    INVALID_STATE_TRANSITION = "INVALID_STATE_TRANSITION"
    NOT_IN_REVIEWABLE_STATE = "NOT_IN_REVIEWABLE_STATE"
    CHECKS_NOT_PASSED = "CHECKS_NOT_PASSED"
    NEED_NOT_VERIFIED = "NEED_NOT_VERIFIED"
    NEED_EXPIRED = "NEED_EXPIRED"
    IDEMPOTENCY_KEY_INVALID = "IDEMPOTENCY_KEY_INVALID"
    PARTNERSHIP_DOC_REQUIRED = "PARTNERSHIP_DOC_REQUIRED"
    SNAPSHOT_FETCH_FAILED = "SNAPSHOT_FETCH_FAILED"
    INVALID_CHECK_TYPE = "INVALID_CHECK_TYPE"
    INVALID_CHECK_STATUS = "INVALID_CHECK_STATUS"
    SOURCE_VERIFICATION_ID_INVALID = "SOURCE_VERIFICATION_ID_INVALID"
    SNAPSHOT_NOT_FOUND = "SNAPSHOT_NOT_FOUND"
    REVIEWER_ALREADY_EXISTS = "REVIEWER_ALREADY_EXISTS"
    RATE_LIMITED = "RATE_LIMITED"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    VALIDATION_ERROR = "VALIDATION_ERROR"
