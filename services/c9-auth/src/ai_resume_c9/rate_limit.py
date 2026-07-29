"""
Redis-backed sliding-window rate limiter for C9 auth (login attempts).
Falls back to in-process limiter if Redis is unavailable.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque


class _InMemoryLimiter:
    def __init__(self, limit: int, window: int) -> None:
        self._limit = limit
        self._window = window
        self._requests: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        reqs = self._requests[key]
        while reqs and now - reqs[0] > self._window:
            reqs.popleft()
        if len(reqs) >= self._limit:
            return False
        reqs.append(now)
        return True


class RedisLoginLimiter:
    """Distributed sliding-window limiter: 10 attempts per 15 minutes per email."""

    LIMIT = 10
    WINDOW_SECONDS = 900  # 15 min

    def __init__(self) -> None:
        self._client = self._connect()
        self._fallback = _InMemoryLimiter(self.LIMIT, self.WINDOW_SECONDS)

    @staticmethod
    def _connect():
        try:
            import redis  # type: ignore[import]
            from ai_resume_c11.config import settings
            r = redis.from_url(settings.redis_url, socket_connect_timeout=1)
            r.ping()
            return r
        except Exception:
            return None

    def allow(self, email: str) -> bool:
        if self._client is None:
            return self._fallback.allow(email)
        try:
            key = f"rl:login:{email}"
            now = time.time()
            window_start = now - self.WINDOW_SECONDS
            pipe = self._client.pipeline()
            pipe.zremrangebyscore(key, "-inf", window_start)
            pipe.zcard(key)
            pipe.zadd(key, {str(now): now})
            pipe.expire(key, self.WINDOW_SECONDS * 2)
            _, count, *_ = pipe.execute()
            return int(count) < self.LIMIT
        except Exception:
            return self._fallback.allow(email)


login_limiter = RedisLoginLimiter()
