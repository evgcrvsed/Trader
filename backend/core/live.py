"""Чем бот занят прямо сейчас. Пишут боты, показывает страница «Сейчас» в кабинете."""

import threading
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any

HOUR = timedelta(hours=1)
MINUTE = timedelta(minutes=1)
STEPS = 40


def now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class Step:
    """Одно дело: что бот делает и с каким предметом. Без имени бота — отдыхает."""

    bot: str
    text: str
    values: tuple[Any, ...] = ()  # что подставить в text. Переводит кабинет, когда показывает: язык могут сменить
    app_id: str = ''
    name: str = ''
    title: str = ''
    icon: str = ''
    number: int = 0  # который по счёту из total. 0 — счёта нет
    total: int = 0
    until: datetime | None = None  # до какого времени отдыхает
    cause: str = ''  # почему: done — дел нет, steam — просит подождать, login — не пускает, proxy, network, crash
    at: datetime = field(default_factory=now)


@dataclass(frozen=True)
class Request:
    """Запрос, на который уже ответили."""

    number: int  # по номеру кабинет отличает новые от тех, что уже показал
    target: str  # куда: market, store, inventory, guard, account, telegram или proxies — через прокси, без входа
    is_ok: bool
    took: int  # миллисекунд
    at: datetime = field(default_factory=now)


@dataclass(frozen=True)
class Shift:
    """Время, когда подряд работал один бот."""

    bot: str
    started_at: datetime
    ended_at: datetime | None = None
    items: int = 0  # сколько предметов успел


class Track:
    """Кто и чем занимался по очереди."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._steps: deque[Step] = deque(maxlen=STEPS)
        self._shifts: deque[Shift] = deque()
        self.step: Step | None = None
        self.queue: list[str] = []  # кто работает следующим

    @property
    def steps(self) -> list[Step]:
        """Последние дела, свежие сверху."""
        with self._lock:
            return list(reversed(self._steps))

    @property
    def shifts(self) -> list[Shift]:
        """На что ушёл последний час."""
        with self._lock:
            return [shift for shift in self._shifts if shift.ended_at is None or shift.ended_at > now() - HOUR]

    def show(self, step: Step) -> None:
        with self._lock:
            if self.step is None or self.step.bot != step.bot:
                self._close_shift()
                self._shifts.append(Shift(step.bot, step.at))
            if step.name and (self.step is None or self.step.name != step.name):  # о предмете бывает и несколько дел подряд
                self._shifts[-1] = replace(self._shifts[-1], items=self._shifts[-1].items + 1)
            self.step = step
            self._steps.append(step)

    @contextmanager
    def rest(self, reason: str, seconds: float, cause: str) -> Iterator[None]:
        """Пауза посреди дела: после неё бот продолжит с того же места."""
        before = self.step
        self.show_rest(reason, seconds, cause)
        yield
        if before:
            self.show(replace(before, at=now()))

    def show_rest(self, reason: str, seconds: float, cause: str) -> None:
        self.show(Step('', reason, until=now() + timedelta(seconds=seconds), cause=cause))

    def stop(self) -> None:
        with self._lock:
            self._close_shift()
            self.step, self.queue = None, []

    def _close_shift(self) -> None:
        if self._shifts and self._shifts[-1].ended_at is None:
            self._shifts[-1] = replace(self._shifts[-1], ended_at=now())
        while self._shifts and self._shifts[0].ended_at and self._shifts[0].ended_at < now() - HOUR:
            self._shifts.popleft()


class Live(Track):
    """Табло всей программы. Торговля в процессе одна, поэтому и оно одно на всех."""

    def __init__(self) -> None:
        super().__init__()
        self.aside = Track()  # что в это же время делают гости через прокси
        self.next_round: datetime | None = None  # когда снова очередь продажи
        self._requests: deque[Request] = deque()
        self._count = 0

    @property
    def requests(self) -> list[Request]:
        """Запросы за последнюю минуту."""
        with self._lock:
            self._forget_requests()
            return list(self._requests)

    def note_request(self, target: str, is_ok: bool, took: float) -> None:
        with self._lock:
            self._count += 1
            self._requests.append(Request(self._count, target, is_ok, round(took * 1000)))
            self._forget_requests()

    def stop(self) -> None:
        super().stop()
        self.aside.stop()
        self.next_round = None

    def _forget_requests(self) -> None:
        while self._requests and self._requests[0].at < now() - MINUTE:
            self._requests.popleft()


live = Live()
