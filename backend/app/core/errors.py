# Owner: M1 (Platform)
"""Domain exceptions. Services raise these; one central handler (Step 1d) turns them into
the standard response  {"error": {"code", "message", "details"}}  with the right HTTP status."""
from __future__ import annotations

from typing import Any


class AppError(Exception):
    status_code = 500
    code = "INTERNAL_ERROR"

    def __init__(self, message: str = "", details: list[dict[str, Any]] | None = None):
        super().__init__(message or self.code)
        self.message = message or self.code
        self.details = details or []

    def to_body(self) -> dict:
        return {"error": {"code": self.code, "message": self.message, "details": self.details}}


class BadRequest(AppError):
    status_code, code = 400, "BAD_REQUEST"


class Unauthenticated(AppError):
    status_code, code = 401, "UNAUTHENTICATED"


class Forbidden(AppError):
    status_code, code = 403, "FORBIDDEN"


class NotFound(AppError):
    status_code, code = 404, "NOT_FOUND"


class Conflict(AppError):
    status_code, code = 409, "CONFLICT"


class PayloadTooLarge(AppError):
    status_code, code = 413, "PAYLOAD_TOO_LARGE"


class ValidationFailed(AppError):
    status_code, code = 422, "VALIDATION_FAILED"


class DependencyUnavailable(AppError):
    status_code, code = 503, "DEPENDENCY_UNAVAILABLE"
