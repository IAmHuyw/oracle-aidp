"""Thread-safe sliding-window Rate Limiter & Login Account Lockout (ISS-09).

Protects:
  - /api/auth/login: max 5 attempts/minute per IP + 15-minute lockout after 5 consecutive failed logins.
  - AI endpoints (/api/agent/chat, /api/chat, /api/smart-notes/analyze): max 20 requests/minute per user/IP.
  - General API: max 180 requests/minute per IP.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple


class RateLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._failed_logins: Dict[str, int] = defaultdict(int)
        self._lockout_until: Dict[str, float] = {}

    def check_rate(self, key: str, limit: int, window_seconds: int = 60) -> Tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._buckets[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(q[0] + window_seconds - now))
                return False, retry_after
            q.append(now)
            return True, 0

    def is_locked_out(self, username: str) -> Tuple[bool, int]:
        key = (username or "").strip().lower()
        now = time.monotonic()
        with self._lock:
            until = self._lockout_until.get(key, 0.0)
            if until > now:
                return True, max(1, int(until - now))
            if until and until <= now:
                self._lockout_until.pop(key, None)
                self._failed_logins.pop(key, None)
            return False, 0

    def record_login_failure(self, username: str, max_failures: int = 5, lockout_seconds: int = 900) -> int:
        key = (username or "").strip().lower()
        with self._lock:
            self._failed_logins[key] += 1
            cnt = self._failed_logins[key]
            if cnt >= max_failures:
                self._lockout_until[key] = time.monotonic() + lockout_seconds
            return cnt

    def record_login_success(self, username: str) -> None:
        key = (username or "").strip().lower()
        with self._lock:
            self._failed_logins.pop(key, None)
            self._lockout_until.pop(key, None)


rate_limiter = RateLimiter()
