"""Redis fixed-window rate limiter (DRD s2.2 / s8 abuse controls).

Fails open: if Redis is unreachable the request is allowed, so a cache outage never takes
the citizen service down (the /health endpoint still reports redis as down).
"""

import logging
from functools import lru_cache

import redis
from redis.backoff import NoBackoff
from redis.retry import Retry
from fastapi import HTTPException, Request

from app.config import get_settings

log = logging.getLogger("welfare.ratelimit")


@lru_cache
def get_redis() -> redis.Redis:
    # Retrying INCR after a lost response can count one request twice.
    return redis.Redis.from_url(get_settings().redis_url, socket_connect_timeout=1, socket_timeout=1,
                                retry=Retry(NoBackoff(), 0), decode_responses=True)


def rate_limit(request: Request) -> None:
    limit = get_settings().rate_limit_per_minute
    ip = request.client.host if request.client else "unknown"
    if get_settings().app_env == "production":
        # Only the private Caddy upstream supplies this header. It overwrites client values.
        ip = request.headers.get("x-portal-ip", ip)
    key = f"rl:{request.url.path}:{ip}"
    try:
        r = get_redis()
        count = r.incr(key)
        if count == 1:
            r.expire(key, 60)
    except redis.RedisError as exc:
        log.warning("rate limiter skipped, redis unavailable: %s", exc)
        return
    if count > limit:
        raise HTTPException(status_code=429, detail="Too many requests. Please wait a minute and try again.")
