"""Redis-backed response caching for read-heavy analysis endpoints.

Design:
- No Redis configured/reachable -> cache functions are transparent no-ops and
  requests are always recomputed (dev on SQLite, degraded mode).
- Cache key includes the business's updated_at timestamp, so any write to the
  business (onboarding, competitor changes, price recording) invalidates
  dependent cached analysis automatically.
- get/set/swallow failures: caching must never break a request.
"""
from __future__ import annotations

import json
import logging
import os
from functools import wraps

from app.core.config import settings

logger = logging.getLogger(__name__)

CACHE_PREFIX = "gum:cache:v1"

_client = None
_client_checked = False


def _redis_enabled() -> bool:
    """Redis is used for caching only when explicitly enabled via env."""
    return os.environ.get("REDIS_ENABLED", "").lower() in {"1", "true", "yes"} or bool(
        os.environ.get("RATELIMIT_STORAGE_URI", "").startswith("redis")
    )


def get_redis():
    """Return a shared Redis client, or None when unavailable. Never raises."""
    global _client, _client_checked
    if not _redis_enabled():
        return None
    if not _client_checked:
        _client_checked = True
        try:
            import redis  # imported lazily so dev machines without Redis are unaffected

            _client = redis.Redis.from_url(
                settings.redis_url, socket_connect_timeout=1, socket_timeout=1,
                decode_responses=True,
            )
            _client.ping()
        except Exception:  # noqa: BLE001
            logger.info("Redis unavailable — response caching disabled")
            _client = None
    return _client


def _reset_client_for_tests() -> None:
    global _client, _client_checked
    _client = None
    _client_checked = False


def _state_fingerprint(db, business_id: int) -> str:
    """Fingerprint of everything the analysis endpoints read.

    Covers the businesses row, the latest financial inputs and the competitor
    list — any of these changing produces a different cache key, so dependent
    cached analysis invalidates automatically.
    """
    try:
        from sqlalchemy import func
        from app.models import Business, Competitor, FinancialInput

        biz_updated = db.query(Business.updated_at).filter(Business.id == business_id).scalar()
        fin = (
            db.query(func.max(FinancialInput.updated_at), func.count(FinancialInput.id))
            .filter(FinancialInput.business_id == business_id)
            .one()
        )
        comp = (
            db.query(func.count(Competitor.id), func.max(Competitor.created_at))
            .filter(Competitor.business_id == business_id)
            .one()
        )
        return f"{biz_updated}|{fin[0]}|{fin[1]}|{comp[0]}|{comp[1]}"
    except Exception:  # noqa: BLE001
        return "0"


def cache_get_json(key: str):
    r = get_redis()
    if r is None:
        return None
    try:
        raw = r.get(key)
        return json.loads(raw) if raw else None
    except Exception:  # noqa: BLE001
        return None


def cache_set_json(key: str, value, ttl: int) -> None:
    r = get_redis()
    if r is None:
        return
    try:
        r.set(key, json.dumps(value), ex=ttl)
    except Exception:  # noqa: BLE001
        logger.debug("cache set failed", exc_info=True)


def cached_analysis(prefix: str, ttl: int = 900):
    """Decorator for GET analysis endpoints with `business` from get_user_business.

    Cache key = prefix + business_id + business.updated_at (+ payload hash for
    POST-style bodies). Responses must be JSON-serializable dicts.
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            db = kwargs.get("db")
            business = kwargs.get("business")
            if db is None or business is None:
                return fn(*args, **kwargs)

            try:
                payload = kwargs.get("payload")
                payload_part = ""
                if payload is not None:
                    payload_part = ":" + str(hash(json.dumps(payload.dict(), sort_keys=True, default=str)))

                key = (f"{CACHE_PREFIX}:{prefix}:{business.id}:{_state_fingerprint(db, business.id)}"
                       f"{payload_part}")
            except Exception:  # noqa: BLE001
                # Cannot build a stable key (unexpected business/db shape):
                # fail open — compute without caching rather than break the request.
                return fn(*args, **kwargs)

            cached = cache_get_json(key)
            if cached is not None:
                return cached

            result = fn(*args, **kwargs)
            cache_set_json(key, result, ttl)
            return result
        return wrapper
    return decorator
