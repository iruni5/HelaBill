"""In-process token-bucket rate limits (§4 "Rate limits").

One API instance on the free tier means an in-memory limiter is enough. Limits
apply per user when signed in and per client IP otherwise.
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from fastapi import Request

from .errors import ApiError


@dataclass
class _Bucket:
    tokens: float
    updated: float


class RateLimiter:
    def __init__(self) -> None:
        self._buckets: dict[tuple[str, str], _Bucket] = {}
        self._lock = threading.Lock()

    def hit(self, name: str, key: str, capacity: int, per_seconds: float) -> float | None:
        """Consume one token. Return None if allowed, else seconds until a token is free."""
        rate = capacity / per_seconds
        now = time.monotonic()
        with self._lock:
            bucket = self._buckets.get((name, key))
            if bucket is None:
                bucket = _Bucket(tokens=float(capacity), updated=now)
                self._buckets[(name, key)] = bucket
            bucket.tokens = min(capacity, bucket.tokens + (now - bucket.updated) * rate)
            bucket.updated = now
            if bucket.tokens >= 1:
                bucket.tokens -= 1
                return None
            return (1 - bucket.tokens) / rate

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


limiter = RateLimiter()


def client_key(request: Request) -> str:
    user_id = getattr(request.state, "user_id", None)
    if user_id:
        return f"user:{user_id}"
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",")[0].strip() if forwarded else ""
    return f"ip:{ip or (request.client.host if request.client else 'unknown')}"


def rate_limit(
    name: str, capacity: Callable[[], int], per_seconds: float
) -> Callable[[Request], Awaitable[None]]:
    """FastAPI dependency factory. ``capacity`` is read lazily from settings."""

    async def dependency(request: Request) -> None:
        retry_after = limiter.hit(name, client_key(request), capacity(), per_seconds)
        if retry_after is not None:
            raise ApiError(
                429,
                "RATE_LIMITED",
                "Too many requests. Please wait and try again.",
                {"retry_after_seconds": math.ceil(retry_after)},
                headers={"Retry-After": str(math.ceil(retry_after))},
            )

    return dependency
