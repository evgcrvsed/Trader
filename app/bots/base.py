import logging
from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import contextmanager

from requests.exceptions import RequestException

from steam.client import SteamClient
from steam.exceptions import ApiException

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

    def __init__(self, steam: SteamClient) -> None:
        self.steam = steam
        self.log = logging.getLogger(self.name)
        self.patience = Patience(self.log)

    @abstractmethod
    def process(self) -> None:
        pass
