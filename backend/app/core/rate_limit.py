"""Bounded in-memory sliding-window rate limiter and proxy-safe client IP helper."""

from collections import OrderedDict, deque
from dataclasses import dataclass
import ipaddress
import threading
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fastapi import Request
    from app.core.config import Settings


@dataclass(frozen=True)
class RateLimitDecision:
    """Result of evaluating a rate-limit bucket."""

    allowed: bool
    retry_after_seconds: int


class InMemoryRateLimiter:
    """Thread-safe bounded in-memory sliding-window rate limiter.

    Note: Because state lives in process memory, limits apply per worker process and
    reset on restart. Production multi-worker deployments should upgrade to a shared store.
    """

    def __init__(self, max_buckets: int = 10_000) -> None:
        self._max_buckets = max_buckets
        self._buckets: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = threading.Lock()

    def check(self, key: str, max_attempts: int, window_seconds: int) -> RateLimitDecision:
        """Check whether key is currently under the limit without recording an attempt."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._buckets.get(key)
            if not bucket:
                return RateLimitDecision(allowed=True, retry_after_seconds=0)
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if not bucket:
                self._buckets.pop(key, None)
                return RateLimitDecision(allowed=True, retry_after_seconds=0)
            self._buckets.move_to_end(key)
            if len(bucket) >= max_attempts:
                retry_after = max(1, int(bucket[0] + window_seconds - now) + 1)
                return RateLimitDecision(allowed=False, retry_after_seconds=retry_after)
            return RateLimitDecision(allowed=True, retry_after_seconds=0)

    def record(self, key: str, window_seconds: int) -> None:
        """Record an event timestamp for key inside the bounded bucket store."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                if len(self._buckets) >= self._max_buckets:
                    self._buckets.popitem(last=False)
                bucket = deque()
                self._buckets[key] = bucket
            else:
                while bucket and bucket[0] <= cutoff:
                    bucket.popleft()
                self._buckets.move_to_end(key)
            bucket.append(now)

    def check_and_record(
        self, key: str, max_attempts: int, window_seconds: int
    ) -> RateLimitDecision:
        """Atomically check the limit and record an attempt if allowed."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                if len(self._buckets) >= self._max_buckets:
                    self._buckets.popitem(last=False)
                bucket = deque()
                self._buckets[key] = bucket
            else:
                while bucket and bucket[0] <= cutoff:
                    bucket.popleft()
                self._buckets.move_to_end(key)

            if len(bucket) >= max_attempts:
                retry_after = max(1, int(bucket[0] + window_seconds - now) + 1)
                return RateLimitDecision(allowed=False, retry_after_seconds=retry_after)

            bucket.append(now)
            return RateLimitDecision(allowed=True, retry_after_seconds=0)

    def clear_key(self, key: str) -> None:
        """Remove a key's failure history (for example after a successful login)."""
        with self._lock:
            self._buckets.pop(key, None)

    def reset(self) -> None:
        """Clear all buckets (intended for automated tests)."""
        with self._lock:
            self._buckets.clear()


auth_rate_limiter = InMemoryRateLimiter()
api_rate_limiter = InMemoryRateLimiter()


def enforce_rate_limit(
    limiter: InMemoryRateLimiter,
    *,
    bucket_key: str,
    max_attempts: int,
    window_seconds: int,
    detail: str,
) -> None:
    """Check and record an attempt, raising HTTP 429 with Retry-After when exceeded."""
    from fastapi import HTTPException, status

    decision = limiter.check_and_record(
        bucket_key,
        max_attempts=max_attempts,
        window_seconds=window_seconds,
    )
    if not decision.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail,
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )


def resolve_client_ip(request: "Request", settings: "Settings") -> str:
    """Resolve client IP safely, optionally stripping a configured number of trusted proxies.

    When ``TRUSTED_PROXY_COUNT`` is 0 (default), spoofable forwarding headers such as
    ``X-Forwarded-For`` are ignored and only the direct peer IP is returned.
    When running behind a reverse proxy (e.g., Render), set ``TRUSTED_PROXY_COUNT >= 1``
    (and optionally ``TRUSTED_PROXY_CIDRS``) so hops appended by trusted proxies are
    stripped from the right side of ``X-Forwarded-For``.
    """
    direct_ip = request.client.host if request.client and request.client.host else "unknown"
    if settings.TRUSTED_PROXY_COUNT <= 0 or direct_ip == "unknown":
        return direct_ip

    if settings.TRUSTED_PROXY_CIDRS:
        try:
            peer_addr = ipaddress.ip_address(direct_ip)
            trusted_nets = [
                ipaddress.ip_network(cidr.strip(), strict=False)
                for cidr in settings.TRUSTED_PROXY_CIDRS
                if cidr.strip()
            ]
            if trusted_nets and not any(peer_addr in net for net in trusted_nets):
                return direct_ip
        except ValueError:
            return direct_ip

    forwarded_for = request.headers.get("x-forwarded-for", "")
    if not forwarded_for:
        return direct_ip

    parts = [part.strip() for part in forwarded_for.split(",") if part.strip()]
    if not parts:
        return direct_ip

    # Walk right-to-left skipping trusted proxy hops appended by known edge infrastructure.
    # Standard Render proxy appends the real client IP right before internal hops.
    target_idx = len(parts) - settings.TRUSTED_PROXY_COUNT
    if target_idx < 0:
        candidate = parts[0]
    else:
        candidate = parts[target_idx]

    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return direct_ip
