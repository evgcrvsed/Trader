import logging
from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from requests.exceptions import RequestException

from core.live import Step, Track, live
from schemas.market_item import ItemKey
from steam.client import SteamClient
from steam.exceptions import ApiException
from steam.schemas import ItemLook

STEAM_ERRORS = (ApiException, RequestException, ValueError, TypeError, LookupError)  # Steam не ответил или ответил не по форме


class Patience:
    """Прощает Steam сбой на отдельном предмете, чтобы остальные не ждали."""

    MAX_FAILURES = 3  # подряд: значит, дело уже не в предмете

    def __init__(self, log: logging.Logger) -> None:
        self.log = log
        self.failures = 0
        self.failed: set[str] = set()  # с ними не вышло и раньше, поэтому их сбои не в счёт

    @contextmanager
    def attempt(self, name: str) -> Iterator[None]:
        try:
            yield
        except STEAM_ERRORS as error:
            if name not in self.failed:
                self.failures += 1
                self.failed.add(name)
            if self.failures == self.MAX_FAILURES:
                self.failures = 0
                raise ApiException('Steam не отвечает на несколько предметов подряд') from error
            self.log.info('%s: Steam ответил с ошибкой, вернусь к нему в следующий раз', name)
        else:
            self.failures = 0
            self.failed.discard(name)


class BaseBot(ABC):
    """Один сценарий. process() делает один проход."""

    name: str
    board: Track = live  # где кабинет видит, чем занят бот

    def __init__(self, steam: SteamClient) -> None:
        self.steam = steam
        self.log = logging.getLogger(self.name)
        self.patience = Patience(self.log)

    @abstractmethod
    def process(self) -> None:
        pass

    def show(
        self, text: str, *values: Any, item: ItemKey = ItemKey('', ''), look: ItemLook = ItemLook(), number: int = 0, total: int = 0,
    ) -> None:
        """Говорит кабинету, чем занят. В лог это не пишем: там было бы по строке каждые пять секунд."""
        self.board.show(Step(self.name, text, values, *item, look.title, look.icon, number, total))
