from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import ClassVar


class RateLimiter:
    """Пауза между любыми двумя запросами к маркету. Один объект на адрес: у потоков лимит общий, а у каждого прокси свой."""

    PENALTY = 30 * 60  # после 429 молчим: если продолжать, Steam блокирует ещё дольше
    # Адрес -> до какого времени молчит. Одно на всех: после смены настроек объект уже новый, а молчать всё равно надо
    _quiet_until: ClassVar[dict[str, float]] = {}

    def __init__(self, per_minute: float, pause: Callable[[float], None] = time.sleep, address: str = '') -> None:
        self.interval = 60 / per_minute
        self.pause = pause
        self.address = address  # пусто — ходит сам аккаунт
        self._lock = threading.Lock()
        self._next_at = 0.0

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            turn = max(now, self._next_at, self._quiet_until.get(self.address, 0.0))
            self._next_at = turn + self.interval
        self.pause(turn - now)

    def punish(self) -> None:
        self._quiet_until[self.address] = time.monotonic() + self.PENALTY

    @property
    def ready_at(self) -> float:
        """Когда с этого адреса можно спросить снова."""
        return max(self._next_at, self._quiet_until.get(self.address, 0.0))

    @property
    def is_quiet(self) -> bool:
        """Steam просил этот адрес не частить, и срок ещё не вышел."""
        return time.monotonic() < self._quiet_until.get(self.address, 0.0)
