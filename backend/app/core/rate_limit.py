"""In-memory sliding-window rate limiter for sensitive endpoints."""
from __future__ import annotations

import collections
import threading
import time
from fastapi import HTTPException, Request

from app.core.config import settings


class SlidingWindowRateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, collections.deque[float]] = collections.defaultdict(collections.deque)
        self._lock = threading.Lock()
        self.enabled: bool = True

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()

    def check(self, bucket: str, limit: int, window_seconds: int = 60) -> None:
        if not self.enabled:
            return
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[bucket]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= limit:
                raise HTTPException(
                    status_code=429,
                    detail="Rate limit exceeded. Please wait a minute and try again.",
                )
            q.append(now)


rate_limiter = SlidingWindowRateLimiter()


def limit_requests(scope: str):
    """Return a FastAPI dependency that limits requests per IP + scope."""
    def _dependency(request: Request) -> None:
        client_ip = request.client.host if request.client else "unknown"
        limit_map = {
            "auth": settings.RATE_LIMIT_AUTH_PER_MIN,
            "upload": settings.RATE_LIMIT_UPLOAD_PER_MIN,
            "chat": settings.RATE_LIMIT_CHAT_PER_MIN,
        }
        limit = limit_map.get(scope, 60)
        rate_limiter.check(f"{scope}:{client_ip}", limit=limit, window_seconds=60)

    return _dependency
