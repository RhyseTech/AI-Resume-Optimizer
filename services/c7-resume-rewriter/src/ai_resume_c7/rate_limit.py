from collections import defaultdict, deque
from time import monotonic

from .config import settings


class UserRateLimiter:
    def __init__(self) -> None:
        self._requests: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, user_id: str) -> bool:
        now = monotonic()
        requests = self._requests[user_id]
        while requests and now - requests[0] > settings.rewrite_rate_window_seconds:
            requests.popleft()
        if len(requests) >= settings.rewrite_rate_limit:
            return False
        requests.append(now)
        return True


user_rate_limiter = UserRateLimiter()
