"""Centralized error handling. Never leaks stack traces or secrets."""
import logging

from flask import current_app, request
from werkzeug.exceptions import HTTPException

from app.common.exceptions.errors import AppError, http_phrase
from app.common.utilities.responses import fail

logger = logging.getLogger("secureops")


def register_error_handlers(app):
    @app.errorhandler(AppError)
    def handle_app_error(err):
        return fail(err.message, err.errors, err.status, err.code)

    @app.errorhandler(HTTPException)
    def handle_http(err):
        return fail(err.description or http_phrase(err.code), status=err.code, code=err.name.lower().replace(" ", "_"))

    @app.errorhandler(Exception)
    def handle_unexpected(err):
        logger.exception("Unhandled error on %s %s", request.method, request.path)
        if current_app.debug and current_app.config.get("TESTING") is False:
            return fail(f"Unexpected server error: {err.__class__.__name__}", status=500, code="server_error")
        return fail("Unexpected server error", status=500, code="server_error")
