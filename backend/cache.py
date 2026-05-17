import os
from typing import Optional
import redis.asyncio as aioredis

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
CACHE_TTL = 86400  # 24 hours — short codes are immutable, no invalidation needed

_redis: aioredis.Redis | None = None


def _get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(REDIS_URL, decode_responses=True)
    return _redis


async def get_cached_url(short_code: str) -> Optional[str]:
    try:
        r = _get_redis()
        return await r.get(f"url:{short_code}")
    except Exception:
        # Cache failure must not break redirects — fail open
        return None


async def set_cached_url(short_code: str, long_url: str) -> None:
    try:
        r = _get_redis()
        await r.set(f"url:{short_code}", long_url, ex=CACHE_TTL)
    except Exception:
        # Cache write failure is non-fatal
        pass