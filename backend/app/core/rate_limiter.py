import secrets
import time
from typing import Any

from fastapi import Depends, HTTPException, Request

from .config import settings as s
from .security import identity


def redis_client() -> Any:
    if s.redis_url:
        from redis.asyncio import Redis

        return Redis.from_url(s.redis_url, decode_responses=True)
    from fakeredis.aioredis import FakeRedis

    return FakeRedis(decode_responses=True)


WINDOW = """
redis.call('ZREMRANGEBYSCORE',KEYS[1],'-inf',ARGV[1]-60000)
if redis.call('ZCARD',KEYS[1]) >= tonumber(ARGV[2]) then return 0 end
redis.call('ZADD',KEYS[1],ARGV[1],ARGV[3])
redis.call('EXPIRE',KEYS[1],61)
return 1
"""


async def limited(request: Request, user: str = Depends(identity)) -> str:
    if not await request.app.state.redis.eval(
        WINDOW,
        1,
        "rate:" + user,
        int(time.time() * 1000),
        s.rate_per_minute,
        secrets.token_hex(12),
    ):
        raise HTTPException(429, "Minute limit reached. Retry shortly.")
    return user


async def reserve(redis, user):
    day = int(time.time() // 86400)
    return await redis.eval(
        """
    if tonumber(redis.call('GET',KEYS[1]) or '0') >= tonumber(ARGV[1]) then return 0 end
    redis.call('INCR',KEYS[1])
    redis.call('EXPIRE',KEYS[1],86400)
    return 1""",
        1,
        f"credits:{day}:{user}",
        s.pool_daily_limit,
    )


async def credits_status(redis, user: str) -> dict[str, int]:
    day = int(time.time() // 86400)
    raw = await redis.get(f"credits:{day}:{user}")
    used = int(raw) if raw else 0
    return {
        "used": used,
        "limit": s.pool_daily_limit,
        "remaining": max(0, s.pool_daily_limit - used),
    }
