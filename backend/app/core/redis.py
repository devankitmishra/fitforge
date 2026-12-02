"""Redis is optional: caching and rate limiting degrade gracefully when it is unavailable."""

import json
import logging
from datetime import date
from typing import Any

from redis.asyncio import Redis

from app.core.config import get_settings

log = logging.getLogger(__name__)
_client: Redis | None = None


def get_redis() -> Redis:
    global _client
    if _client is None:
        _client = Redis.from_url(get_settings().redis_url, decode_responses=True, socket_timeout=2)
    return _client


async def cache_get(key: str) -> Any | None:
    try:
        raw = await get_redis().get(key)
        return json.loads(raw) if raw else None
    except Exception:  # noqa: BLE001 — cache must never break a request
        log.warning("redis unavailable for cache_get")
        return None


async def cache_set(key: str, value: Any, ttl_seconds: int = 3600) -> None:
    try:
        await get_redis().set(key, json.dumps(value), ex=ttl_seconds)
    except Exception:  # noqa: BLE001
        log.warning("redis unavailable for cache_set")


async def hit_daily_limit(user_id: int, bucket: str, limit: int) -> bool:
    """Increment a per-user daily counter. Returns True when the limit is exceeded."""
    key = f"rl:{bucket}:{user_id}:{date.today().isoformat()}"
    try:
        r = get_redis()
        count = await r.incr(key)
        if count == 1:
            await r.expire(key, 86400)
        return count > limit
    except Exception:  # noqa: BLE001 — fail open if Redis is down
        return False
