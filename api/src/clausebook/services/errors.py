"""Expected failures. The HTTP layer turns each into the same error shape."""

from typing import Literal

ErrorCode = Literal[
    "invalid_request",
    "not_found",
    "answers_unavailable",
    "daily_limit_reached",
    "budget_spent",
    "busy",
    "unreadable_pdf",
    "file_too_large",
    "upload_limit_reached",
    "changed_elsewhere",
    "model_failed",
    "internal",
]


class ServiceError(Exception):
    def __init__(self, code: ErrorCode, message: str, status: int) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def not_found(what: str) -> ServiceError:
    return ServiceError("not_found", f"{what} was not found. It may have expired.", 404)
