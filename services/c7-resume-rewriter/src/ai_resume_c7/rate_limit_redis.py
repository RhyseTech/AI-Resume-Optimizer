"""
Redis-backed sliding-window rate limiter for C7.
Falls back to the in-process limiter if Redis is unavailable (dev/test mode).
"""
from __future__ import annotations

import time

from .config import settings
from .rate_limit import UserRateLimiter  # in-process fallback


class RedisUserRateLimiter:
    """
    Distributed sliding-window rate limiter backed by a Redis sorted set.

    Key pattern: ``rl:c7:{user_id}``
    Members are Unix timestamps (float); score == timestamp so ZRANGEBYSCORE
    gives the sliding window efficiently.
    """

    def __init__(self) -> None:
        self._client = self._connect()
        self._fallback = UserRateLimiter()

    @staticmethod
    def _connect():
        try:
            import redis  # type: ignore[import]
            r = redis.from_url(settings.redis_url, socket_connect_timeout=1)
            r.ping()
            return r
        except Exception:
            return None

    def allow(self, user_id: str) -> bool:
        if self._client is None:
            return self._fallback.allow(user_id)
        try:
            key = f"rl:c7:{user_id}"
            now = time.time()
            window_start = now - settings.rewrite_rate_window_seconds
            pipe = self._client.pipeline()
            # Remove entries outside the current window
            pipe.zremrangebyscore(key, "-inf", window_start)
            # Count remaining entries in the window
            pipe.zcard(key)
            # Add current timestamp
            pipe.zadd(key, {str(now): now})
            # Expire the key after two window lengths
            pipe.expire(key, int(settings.rewrite_rate_window_seconds * 2))
            _, count, *_ = pipe.execute()
            return int(count) < settings.rewrite_rate_limit
        except Exception:
            # Redis error — fall through to in-process limiter
            return self._fallback.allow(user_id)


# Module-level singleton
redis_rate_limiter = RedisUserRateLimiter()
