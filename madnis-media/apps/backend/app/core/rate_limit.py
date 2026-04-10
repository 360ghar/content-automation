"""In-memory token bucket rate limiter."""

import asyncio
import logging
import time
from collections import defaultdict

logger = logging.getLogger(__name__)

_BUCKET_TTL_SECONDS = 3600  # Evict buckets idle for 1 hour


class TokenBucket:
    """Per-key token bucket."""

    def __init__(self, rate: float, capacity: int):
        self.rate = rate  # tokens per second
        self.capacity = capacity
        self.tokens = float(capacity)
        self.last_refill = time.monotonic()
        self._lock = asyncio.Lock()

    async def consume(self) -> bool:
        async with self._lock:
            now = time.monotonic()
            elapsed = now - self.last_refill
            self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
            self.last_refill = now
            if self.tokens >= 1.0:
                self.tokens -= 1.0
                return True
            return False

    @property
    def retry_after(self) -> float:
        if self.tokens >= 1.0:
            return 0.0
        return (1.0 - self.tokens) / self.rate


class RateLimiter:
    """Rate limiter with per-user buckets for different endpoint categories."""

    def __init__(self):
        self._buckets: dict[str, dict[str, TokenBucket]] = defaultdict(dict)
        self._bucket_last_access: dict[str, float] = {}  # user_id -> monotonic timestamp
        # category: (rate_per_second, burst_capacity)
        self._limits: dict[str, tuple[float, int]] = {
            "auth": (5 / 60, 10),  # 5 per minute, burst 10
            "chat": (20 / 60, 20),  # 20 per minute
            "pipeline": (10 / 60, 10),  # 10 per minute
            "general": (100 / 60, 100),  # 100 per minute
        }

    def _get_bucket(self, user_id: str, category: str) -> TokenBucket:
        if category not in self._buckets[user_id]:
            rate, capacity = self._limits.get(category, self._limits["general"])
            self._buckets[user_id][category] = TokenBucket(rate, capacity)
        self._bucket_last_access[user_id] = time.monotonic()
        return self._buckets[user_id][category]

    def _evict_stale_buckets(self) -> None:
        """Remove per-user bucket dicts that haven't been accessed recently."""
        now = time.monotonic()
        stale_users = [
            user_id
            for user_id, last_access in self._bucket_last_access.items()
            if now - last_access > _BUCKET_TTL_SECONDS
        ]
        for user_id in stale_users:
            self._buckets.pop(user_id, None)
            self._bucket_last_access.pop(user_id, None)

    async def check(self, user_id: str, category: str = "general") -> tuple[bool, float]:
        self._evict_stale_buckets()
        bucket = self._get_bucket(user_id, category)
        allowed = await bucket.consume()
        return allowed, bucket.retry_after

    def reset(self) -> None:
        """Clear all buckets (useful in tests)."""
        self._buckets.clear()
        self._bucket_last_access.clear()


# Global singleton
rate_limiter = RateLimiter()


def categorize_path(path: str) -> str:
    if "/auth/" in path:
        return "auth"
    if "/messages" in path:
        return "chat"
    if "/pipeline" in path:
        return "pipeline"
    return "general"
