"""
Internal rate limiting, independent of (and in addition to) Telegram's own
FloodWait errors. This exists so the bot backs off *before* Telegram ever
has to tell it to.

Backed by Redis so limits are respected across multiple worker processes.
"""
from __future__ import annotations

import time

from redis.asyncio import Redis

from app.utils.exceptions import FloodWaitLocalError


class TokenBucketRateLimiter:
    """A simple sliding-window limiter implemented with a Redis sorted set."""

    def __init__(self, redis: Redis, *, key_prefix: str, limit: int, window_seconds: int = 60):
        self._redis = redis
        self._key_prefix = key_prefix
        self._limit = limit
        self._window = window_seconds

    def _key(self, identity: str) -> str:
        return f"ratelimit:{self._key_prefix}:{identity}"

    async def check(self, identity: str) -> None:
        """Raise FloodWaitLocalError if `identity` (e.g. account id) is over the limit."""
        key = self._key(identity)
        now = time.time()
        window_start = now - self._window

        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.zremrangebyscore(key, 0, window_start)
            pipe.zcard(key)
            pipe.zadd(key, {str(now): now})
            pipe.expire(key, self._window)
            _, count, *_ = await pipe.execute()

        if count >= self._limit:
            oldest = await self._redis.zrange(key, 0, 0, withscores=True)
            retry_after = self._window
            if oldest:
                retry_after = max(0.0, self._window - (now - oldest[0][1]))
            raise FloodWaitLocalError(retry_after)

    async def remaining(self, identity: str) -> int:
        key = self._key(identity)
        window_start = time.time() - self._window
        await self._redis.zremrangebyscore(key, 0, window_start)
        count = await self._redis.zcard(key)
        return max(0, self._limit - count)
