"""D7: Standard hata yanıtı + D9: Pagination meta."""
from typing import Any
from pydantic import BaseModel


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    details: dict[str, Any] | None = None


class PaginationMeta(BaseModel):
    limit: int
    next_cursor: str | None = None
    has_more: bool


class PaginatedResponse(BaseModel):
    items: list[Any]
    pagination: PaginationMeta
