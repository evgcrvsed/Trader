from __future__ import annotations

import threading
import time
from collections.abc import Callable


class RateLimiter:
    """Пауза между любыми двумя запросами к маркету. Один объект на адрес: у потоков лимит общий."""

    PENALTY = 30 * 60  # после 429 молчим: если продолжать, Steam блокирует ещё дольше

    def __init__(self, per_minute: float, pause: Callable[[float], None] = time.sleep) -> None:
        self.interval = 60 / per_minute
        self.pause = pause
        self._lock = threading.Lock()
        self._next_at = 0.0

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            turn = max(now, self._next_at)
            self._next_at = turn + self.interval
        self.pause(turn - now)

    def punish(self) -> None:
        with self._lock:
            self._next_at = max(self._next_at, time.monotonic() + self.PENALTY)
