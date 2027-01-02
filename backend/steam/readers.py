"""Кто читает маркет: сам аккаунт, по одному запросу, или много гостей, и каждый через свой прокси со своим лимитом."""

from __future__ import annotations

import queue
import threading
import time
from abc import ABC, abstractmethod
from collections import defaultdict, deque
from collections.abc import Callable, Iterable, Iterator
from typing import TYPE_CHECKING, TypeVar

from requests.exceptions import RequestException

from core.control import Stopper, StopRequested
from steam.exceptions import ApiException, InvalidCredentials, TooManyRequests
from steam.limiter import RateLimiter
from steam.market import Priced, SteamMarket
from steam.models import GameOptions
from steam.schemas import ItemPage, OrderBook, SearchPage
from steam.session import SteamSession
from steam.store import SteamStore

if TYPE_CHECKING:
    from schemas.proxy import ProxyRead
    from steam.client import SteamClient

NAME = 'Trader/2.0'  # гостю с именем, под которым ходит аккаунт, Steam часто отказывает
PER_MINUTE = 10
TRIES = 4  # столько гостей пробуют прочитать одно и то же
MAX_FAILURES = 3  # столько раз подряд не вышло: прокси пора отдохнуть
SPARE = 5  # столько гостей ждут рядом: если у кого-то не выйдет, дело сразу возьмёт другой
REST = 10 * 60
RATE_LIFETIME = 6 * 60 * 60
# По этой вещи узнаём курс: она дорогая, поэтому копейки его не портят, и продают её всегда
REFERENCE = (GameOptions.CS.app_id, 'AWP | Asiimov (Field-Tested)')

FAILURES = (ApiException, RequestException, ValueError, TypeError, LookupError)  # Steam не ответил или ответил не по форме

Thing = TypeVar('Thing')
Answer = TypeVar('Answer')


class Reader(ABC):
    """Читает маркет и магазин. load получает того, кто читает: у него есть market и store."""

    pages: int  # сколько страниц списка брать за один проход

    @abstractmethod
    def read(self, load: Callable[..., Answer], things: Iterable[Thing]) -> Iterator[tuple[Thing, Answer | Exception]]:
        """Спрашивает о каждом из things. Если о чём-то узнать не вышло, вместо ответа будет ошибка."""

    def ask(self, load: Callable[..., Answer]) -> Answer:
        """Один вопрос."""
        _, answer = next(self.read(lambda reader, _: load(reader), [None]))
        return unwrap(answer)


def unwrap(answer: Answer | Exception) -> Answer:
    if isinstance(answer, Exception):
        raise answer
    return answer


class AccountReader(Reader):
    """Читает сам аккаунт: медленно, зато без прокси."""

    pages = 1

    def __init__(self, steam: SteamClient) -> None:
        self.steam = steam

    def read(self, load: Callable[..., Answer], things: Iterable[Thing]) -> Iterator[tuple[Thing, Answer | Exception]]:
        for thing in things:
            try:
                answer = load(self.steam, thing)
            except FAILURES as error:
                answer = error
            yield thing, answer


class Rates:
    """Курсы самого Steam. Гостю он отвечает в валюте страны прокси, и попросить другую почти нигде нельзя."""

    def __init__(self, currency: int) -> None:
        self.currency = currency
        self._locks: defaultdict[int, threading.Lock] = defaultdict(threading.Lock)
        self._rates: dict[int, tuple[float, float]] = {}  # валюта -> курс и когда узнали

    def get(self, currency: int, market: GuestMarket) -> float:
        with self._locks[currency]:  # остальным гостям с той же валютой проще подождать, чем спрашивать самим
            rate, known_at = self._rates.get(currency, (0.0, 0.0))
            if not rate or time.monotonic() - known_at > RATE_LIFETIME:
                try:
                    # Обе цены из одного места и с названной валютой: поиск и страница предмета отвечают гостю в разных
                    rate = market.get_lowest_price(*REFERENCE, self.currency) / market.get_lowest_price(*REFERENCE, currency)
                except TooManyRequests:  # цену в рублях этому адресу не дают, а остальное он прочитать может
                    raise ApiException('Не узнал курс') from None
                self._rates[currency] = rate, time.monotonic()
            return rate


class GuestMarket(SteamMarket):
    """Маркет глазами гостя: цены переводим в нужную валюту сами."""

    def __init__(self, session: SteamSession, rates: Rates) -> None:
        super().__init__(session)
        self.currency = rates.currency
        self.rates = rates

    def _accept(self, priced: Priced) -> Priced:
        if priced.currency in (self.currency, None):
            return priced
        return priced.exchange(self.rates.get(priced.currency, self), self.currency)

    def get_item(self, app_id: str, name: str) -> ItemPage:
        item = super().get_item(app_id, name)
        return item.model_copy(update={'book': self.make_lot_exact(app_id, name, item.book)})

    def make_lot_exact(self, app_id: str, name: str, book: OrderBook) -> OrderBook:
        """Самый дешёвый лот узнаём отдельно и точно, в рублях. Заявки и продажи гостю так не отдают."""
        if not book.is_rough or not book.has_sellers:
            return book
        try:
            price = self.get_lowest_price(app_id, name, self.currency)
        except (TooManyRequests, ApiException):  # не каждому адресу отвечают и на это, тогда обойдёмся примерной
            return book
        return book.model_copy(update={'sell_order': price, 'lot_error': 0})

    def search(self, *args, **kwargs) -> SearchPage:
        page = super().search(*args, **kwargs)
        return page.model_copy(update={'items': [self._accept(item) for item in page.items]})


class Guest:
    """Читает маркет и магазин через один прокси."""

    def __init__(self, proxy: ProxyRead, rates: Rates, stopper: Stopper, note: Callable[..., None]) -> None:
        self.url = proxy.url
        self.limiter = RateLimiter(PER_MINUTE, stopper.pause, address=proxy.label)
        session = SteamSession(limiter=self.limiter)
        session.http.trust_env = False
        session.http.proxies = {'https': proxy.url}
        session.http.headers.update({'User-Agent': NAME, 'Accept-Language': 'ru'})
        session.http.hooks['response'].append(note)
        self.market = GuestMarket(session, rates)
        self.store = SteamStore(session)
        self.failures = 0
        self.resume_at = 0.0

    @property
    def is_ready(self) -> bool:
        return not self.limiter.is_quiet and time.monotonic() >= self.resume_at

    def note_failure(self) -> None:
        self.failures += 1
        if self.failures >= MAX_FAILURES:
            self.failures, self.resume_at = 0, time.monotonic() + REST


class GuestPool(Reader):
    """Раздаёт чтение гостям: каждый берёт следующее дело, как только Steam ему разрешит."""

    pages = 60

    def __init__(self, load_proxies: Callable[[], list[ProxyRead]], currency: int, stopper: Stopper, note: Callable[..., None]) -> None:
        self.load_proxies = load_proxies
        self.rates = Rates(currency)
        self.stopper = stopper
        self.note = note
        self._guests: dict[str, Guest] = {}

    def refresh(self) -> None:
        """Список прокси владелец может поменять в любую минуту, да и сами они иногда замолкают."""
        known = self._guests
        self._guests = {
            proxy.url: known.get(proxy.url) or Guest(proxy, self.rates, self.stopper, self.note) for proxy in self.load_proxies()
        }

    @property
    def is_ready(self) -> bool:
        return any(guest.is_ready for guest in self._guests.values())

    @property
    def guests(self) -> list[Guest]:
        """Кто готов читать, сначала те, кому ждать меньше."""
        return sorted((guest for guest in self._guests.values() if guest.is_ready), key=lambda guest: guest.limiter.ready_at)

    def read(self, load: Callable[..., Answer], things: Iterable[Thing]) -> Iterator[tuple[Thing, Answer | Exception]]:
        """Ответы приходят в том порядке, в каком успевают гости."""
        tasks = deque((thing, 1) for thing in things)
        left, answers, is_over = len(tasks), queue.SimpleQueue(), threading.Event()

        def work(guest: Guest) -> None:
            while not is_over.is_set() and guest.is_ready:
                try:
                    thing, number = tasks.popleft()
                except IndexError:  # всё роздано, но у кого-то может не выйти, тогда его дело вернётся
                    is_over.wait(0.2)
                    continue
                try:
                    answer = load(guest, thing)
                except StopRequested:
                    return
                except TooManyRequests:  # этот адрес отдыхает, дело достанется другому
                    guest.resume_at = time.monotonic() + REST  # после отказа магазина ограничитель маркета паузу не держит
                    tasks.appendleft((thing, number))
                except (*FAILURES, InvalidCredentials) as error:
                    guest.note_failure()
                    if number < TRIES:
                        tasks.append((thing, number + 1))
                    else:
                        answers.put((thing, ApiException('Steam не отвечает гостям: %s', type(error).__name__)))
                else:
                    guest.failures = 0
                    answers.put((thing, answer))

        threads = [threading.Thread(target=work, args=(guest,), name='guest', daemon=True) for guest in self.guests[:left + SPARE]]
        for thread in threads:
            thread.start()
        try:
            while left:
                self.stopper.pause()  # торговлю могли остановить
                try:
                    answer = answers.get(timeout=1)
                except queue.Empty:
                    self.stopper.pause()  # гости разошлись, потому что торговлю остановили
                    if not any(thread.is_alive() for thread in threads) and answers.empty():
                        raise ApiException('Прокси больше не отвечают') from None
                else:
                    left -= 1
                    yield answer
        finally:
            is_over.set()
