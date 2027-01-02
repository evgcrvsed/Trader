from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import ClassVar


class RateLimiter:
    """Пауза между любыми двумя запросами к маркету с одного адреса. У каждого прокси адрес свой.

    Время хранится по адресам и общее на всю программу: после смены настроек объект уже новый, а лимит у Steam прежний.
    """

    PENALTY = 30 * 60  # после 429 молчим: если продолжать, Steam блокирует ещё дольше
    _lock = threading.Lock()
    _next_at: ClassVar[dict[str, float]] = {}
    _quiet_until: ClassVar[dict[str, float]] = {}

    def __init__(self, per_minute: float, pause: Callable[[float], None] = time.sleep, address: str = '') -> None:
        self.interval = 60 / per_minute
        self.pause = pause
        self.address = address  # пусто — ходит сам аккаунт

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            turn = max(now, self.ready_at)
            self._next_at[self.address] = turn + self.interval
        self.pause(turn - now)

    def sit_out(self) -> None:
        """Если Steam просил не частить, ждёт конца этого срока: входить в это время тоже нельзя."""
        if self.is_quiet:
            self.pause(self._quiet_until[self.address] - time.monotonic())

    def punish(self) -> None:
        self._quiet_until[self.address] = time.monotonic() + self.PENALTY

    @property
    def ready_at(self) -> float:
        """Когда с этого адреса можно спросить снова."""
        return max(self._next_at.get(self.address, 0.0), self._quiet_until.get(self.address, 0.0))

    @property
    def is_quiet(self) -> bool:
        """Steam просил этот адрес не частить, и срок ещё не вышел."""
        return time.monotonic() < self._quiet_until.get(self.address, 0.0)
