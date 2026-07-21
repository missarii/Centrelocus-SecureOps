"""Typed application exceptions mapped to HTTP status codes."""
from http import HTTPStatus


class AppError(Exception):
    status = 400
    code = "bad_request"

    def __init__(self, message: str, errors=None, status: int | None = None, code: str | None = None):
        super().__init__(message)
        self.message = message
        self.errors = errors
        if status is not None:
            self.status = status
        if code is not None:
            self.code = code


class ValidationError(AppError):
    status = 422
    code = "validation_error"


class AuthenticationError(AppError):
    status = 401
    code = "authentication_error"


class PermissionDenied(AppError):
    status = 403
    code = "forbidden"


class NotFoundError(AppError):
    status = 404
    code = "not_found"


class ConflictError(AppError):
    status = 409
    code = "conflict"


class RateLimitError(AppError):
    status = 429
    code = "rate_limited"


class UnavailableError(AppError):
    status = 503
    code = "unavailable"


def http_phrase(status: int) -> str:
    try:
        return HTTPStatus(status).phrase
    except ValueError:
        return "Error"
