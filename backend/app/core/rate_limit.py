"""Redis-backed rate limiting with in-memory fallback for dev/test.

The limiter is applied selectively: auth (brute force), AI chat (cost),
and PDF reports (CPU). Read-heavy analysis endpoints stay unlimited.

Disable with RATELIMIT_ENABLED=false (used by the test suite, where all
requests share one client IP and would otherwise cascade into 429s).
"""
from __future__ import annotations

import os

from fastapi import APIRouter, Request
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.core.config import settings


def _key_fn(request: Request) -> str:
    # Behind nginx, use the forwarded client IP; fall back to direct peer.
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return get_remote_address(request)


def _storage_uri() -> str | None:
    # Set RATELIMIT_STORAGE_URI to override; defaults to Redis in docker.
    return os.environ.get("RATELIMIT_STORAGE_URI") or (
        settings.redis_url if os.environ.get("REDIS_ENABLED", "").lower() in {"1", "true", "yes"}
        else None  # in-memory (per-process) limiter for dev/test
    )


def _enabled() -> bool:
    # RATELIMIT_ENABLED=false/0/no/off disables the limiter (used by the test suite).
    return os.environ.get("RATELIMIT_ENABLED", "true").strip().lower() not in {
        "0", "false", "no", "off"
    }


limiter = Limiter(
    key_func=_key_fn,
    storage_uri=_storage_uri(),
    enabled=_enabled(),
    # If Redis backs the storage (docker), tolerate Redis blips by falling back
    # to in-memory counting instead of failing requests.
    in_memory_fallback_enabled=bool(_storage_uri()),
    # headers_enabled stays False: slowapi only supports header injection on
    # endpoints that declare a `response: Response` parameter; enabling it
    # globally raises "parameter `response` must be an instance of
    # starlette.responses.Response" on every limited route. The 429 handler
    # below already sets Retry-After, which is what the frontend needs.
)
# slowapi's __init__ re-reads RATELIMIT_ENABLED through decouple, which returns
# the RAW STRING "false" (truthy in Python) instead of a bool — silently keeping
# the limiter ON even when we asked it off. Re-assert our own parse AFTER
# construction so the env var wins reliably in both directions.
limiter.enabled = _enabled()


def _handle_rate_limit(request: Request, exc: Exception) -> dict:
    from fastapi.responses import JSONResponse

    retry = getattr(exc, "retry_after", 60)
    return JSONResponse(
        status_code=429,
        content={"detail": "Too many requests. Please wait a minute and try again."},
        headers={"Retry-After": str(int(retry) or 60)},
    )


def install_rate_limiter(app, exception_handler=None) -> None:
    """Register the limiter state and 429 handler on the FastAPI app."""
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _handle_rate_limit)


def limit_auth() -> str:
    """Decorator factory values for auth endpoints (brute-force defence)."""
    return "20/minute"


# Explicit limits per endpoint group
AUTH_LIMIT = "20/minute"
CHAT_LIMIT = "30/minute"
REPORT_LIMIT = "6/minute"
GEO_LIMIT = "30/minute"

__all__ = [
    "limiter", "install_rate_limiter", "APIRouter", "RateLimitExceeded",
    "AUTH_LIMIT", "CHAT_LIMIT", "REPORT_LIMIT", "GEO_LIMIT", "limit_auth",
]
