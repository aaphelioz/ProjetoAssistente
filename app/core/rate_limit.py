"""Rate limit em memória para tentativas de login e recuperação.

Em instâncias múltiplas, substituir por Redis; a interface já isola a política.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from app.core.config import settings
from app.core.errors import RateLimited


class LoginRateLimiter:
    def __init__(self) -> None:
        self._attempts: dict[str, deque[float]] = defaultdict(deque)
        self._locked_until: dict[str, float] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _keys(email: str, ip: str) -> list[str]:
        return [f"ip:{ip}", f"account:{email.lower().strip()}"]

    def check(self, email: str, ip: str) -> None:
        now = time.monotonic()
        with self._lock:
            for key in self._keys(email, ip):
                until = self._locked_until.get(key, 0.0)
                if until > now:
                    raise RateLimited(
                        f"Muitas tentativas. Aguarde {int(until - now)} segundos."
                    )
                if until and until <= now:
                    self._locked_until.pop(key, None)
                    self._attempts[key].clear()

    def record_failure(self, email: str, ip: str) -> None:
        now = time.monotonic()
        with self._lock:
            for key in self._keys(email, ip):
                attempts = self._attempts[key]
                attempts.append(now)
                cutoff = now - settings.login_window_seconds
                while attempts and attempts[0] < cutoff:
                    attempts.popleft()
                if len(attempts) >= settings.login_max_attempts:
                    self._locked_until[key] = now + settings.login_lockout_seconds
                    attempts.clear()

    def clear(self, email: str, ip: str) -> None:
        with self._lock:
            for key in self._keys(email, ip):
                self._attempts.pop(key, None)
                self._locked_until.pop(key, None)


login_limiter = LoginRateLimiter()
