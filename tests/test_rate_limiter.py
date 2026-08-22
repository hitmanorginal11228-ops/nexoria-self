import pytest
from fakeredis.aioredis import FakeRedis

from app.utils.exceptions import FloodWaitLocalError
from app.utils.rate_limiter import TokenBucketRateLimiter


@pytest.mark.asyncio
async def test_allows_up_to_limit():
    redis = FakeRedis()
    limiter = TokenBucketRateLimiter(redis, key_prefix="test", limit=3, window_seconds=60)

    for _ in range(3):
        await limiter.check("account-1")  # should not raise


@pytest.mark.asyncio
async def test_blocks_over_limit():
    redis = FakeRedis()
    limiter = TokenBucketRateLimiter(redis, key_prefix="test", limit=2, window_seconds=60)

    await limiter.check("account-1")
    await limiter.check("account-1")

    with pytest.raises(FloodWaitLocalError):
        await limiter.check("account-1")


@pytest.mark.asyncio
async def test_limits_are_per_identity():
    redis = FakeRedis()
    limiter = TokenBucketRateLimiter(redis, key_prefix="test", limit=1, window_seconds=60)

    await limiter.check("account-1")
    await limiter.check("account-2")  # different identity — should not raise
