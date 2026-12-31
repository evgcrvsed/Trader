from __future__ import annotations

import threading
import time
from collections.abc import Callable


class RateLimiter:
    """Пауза между любыми двумя запросами к маркету. Один объект на адрес: у потоков лимит общий."""

    FIRST_PENALTY = 15 * 60
    MAX_PENALTY = 60 * 60

    def __init__(self, per_minute: float, pause: Callable[[float], None] = time.sleep) -> None:
        self.interval = 60 / per_minute
        self.pause = pause
        self._lock = threading.Lock()
        self._next_at = 0.0
        self._penalty = self.FIRST_PENALTY

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            turn = max(now, self._next_at)
            self._next_at = turn + self.interval
        self.pause(turn - now)

    def punish(self) -> float:
        """После 429 молчим, с каждым разом дольше. Возвращает длину паузы."""
        with self._lock:
            penalty = self._penalty
            self._penalty = min(penalty * 2, self.MAX_PENALTY)
            self._next_at = max(self._next_at, time.monotonic() + penalty)
            return penalty

    def forgive(self) -> None:
        with self._lock:
            self._penalty = self.FIRST_PENALTY
