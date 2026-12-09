from __future__ import annotations

import logging
import time
from functools import lru_cache

import redis

from app.core.config.settings import get_settings
from app.core.errors import RateLimitedError

logger = logging.getLogger("synora.rate_limit")


@lru_cache
def get_redis() -> redis.Redis:
    return redis.Redis.from_url(get_settings().redis_url, decode_responses=True)


def enforce_rate_limit(bucket: str, limit: int, window_seconds: int = 60) -> None:
    """Fixed-window limiter backed by Redis; fails closed for authentication buckets."""
    window = int(time.time() // window_seconds)
    key = f"synora:ratelimit:{bucket}:{window}"
    try:
        client = get_redis()
        pipeline = client.pipeline()
        pipeline.incr(key)
        pipeline.expire(key, window_seconds + 1)
        count, _ = pipeline.execute()
    except redis.RedisError as error:
        logger.warning("rate limiter unavailable", extra={"bucket": bucket.split(":")[0]})
        if bucket.startswith("login"):
            raise RateLimitedError("Authentication temporarily unavailable") from error
        return
    if int(count) > limit:
        raise RateLimitedError("Too many requests", details={"retry_after_seconds": window_seconds})
