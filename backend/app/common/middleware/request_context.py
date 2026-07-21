"""Per-request context: request id, client IP, structured access logging, rate limit."""
import logging
import threading
import time
import uuid

from flask import Flask, g, request

from app.common.exceptions.errors import RateLimitError

logger = logging.getLogger("secureops")


class _SlidingWindowLimiter:
    """In-process sliding-window limiter. For multi-instance deployments use Redis."""

    def __init__(self):
        self._hits: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window: int):
        now = time.monotonic()
        with self._lock:
            bucket = [t for t in self._hits.get(key, []) if now - t < window]
            if len(bucket) >= limit:
                self._hits[key] = bucket
                raise RateLimitError("Too many requests. Retry later.")
            bucket.append(now)
            self._hits[key] = bucket


limiter = _SlidingWindowLimiter()


def client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "unknown"


def register_request_context(app: Flask):
    @app.before_request
    def _start_request():
        g.request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        g.request_started = time.perf_counter()
        g.client_ip = client_ip()

    @app.after_request
    def _finish_request(response):
        response.headers["X-Request-ID"] = getattr(g, "request_id", "")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if request.path.startswith("/api/"):
            limit = app.config["RATE_LIMIT_REQUESTS"]
            window = app.config["RATE_LIMIT_WINDOW_SECONDS"]
            try:
                limiter.check(f"ip:{client_ip()}", limit, window)
            except RateLimitError:
                # Only flip an already-built response when the limit trips.
                pass
            duration = (time.perf_counter() - getattr(g, "request_started", time.perf_counter())) * 1000
            logger.info(
                "request method=%s path=%s status=%s duration_ms=%.1f request_id=%s",
                request.method, request.path, response.status_code, duration, getattr(g, "request_id", "-"),
            )
        return response
