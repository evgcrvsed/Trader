"""Кто читает маркет: сам аккаунт, по одному запросу, или много гостей, и каждый через свой прокси со своим лимитом."""

from __future__ import annotations

import queue
import threading
import time
from abc import ABC, abstractmethod
from collections import defaultdict, deque
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from functools import partial
from typing import TYPE_CHECKING, Any, TypeVar

from requests.exceptions import RequestException

from core.control import Stopper, StopRequested
from steam.exceptions import ApiException, InvalidCredentials, TooManyRequests
from steam.limiter import RateLimiter
from steam.market import Priced, SteamMarket
from steam.models import GameOptions
from steam.schemas import ItemPage, OrderBook, SearchPage
from steam.session import ProxyAdapter, SteamSession
from steam.store import SteamStore

if TYPE_CHECKING:
    from schemas.proxy import ProxyRead
    from steam.client import SteamClient

NAME = 'Trader/2.0'  # гостю с именем, под которым ходит аккаунт, Steam часто отказывает
TRIES = 4  # столько гостей пробуют прочитать одно и то же
MAX_FAILURES = 3  # столько раз подряд не вышло: прокси пора отдохнуть
SPARE = 5  # столько гостей ждут рядом: если у кого-то не выйдет, дело сразу возьмёт другой
REST = 10 * 60  # после сбоев. А если Steam попросил не частить, отдыхает дольше
RATE_LIFETIME = 6 * 60 * 60
# По этой вещи узнаём курс: она дорогая, поэтому копейки его не портят, и продают её всегда
REFERENCE = (GameOptions.CS.app_id, 'AWP | Asiimov (Field-Tested)')

FAILURES = (ApiException, RequestException, ValueError, TypeError, LookupError)  # Steam не ответил или ответил не по форме

Thing = TypeVar('Thing')
Answer = TypeVar('Answer')


class Desk(StrEnum):
    """Окошки Steam. Лимит у каждого свой, и отказывает он в них по отдельности: половине прокси даёт только стаканы."""

    PAGES = 'pages'  # страницы сайта, поиск и продажи предмета. Лимит на них общий
    BOOKS = 'books'  # стаканы
    PRICES = 'prices'  # самый дешёвый лот точно, в рублях
    STORE = 'store'


# Сколько запросов в минуту Steam терпит с одного адреса сколько угодно долго. При 18 страницах он уже через шесть минут просит паузу
# на полчаса, при 32 — через четыре. Стаканы отдаёт без отказов, там хватает общей настройки
MOST_PER_MINUTE = {Desk.PAGES: 11, Desk.PRICES: 11}


@dataclass(frozen=True)
class Errand:
    """Что спросить и в каком окошке. load получает того, кто читает, и предмет.

    Вместо ответа load может вернуть следующее дело: тогда ответом будет то, что узнают там, пусть и другой гость.
    """

    desk: Desk
    load: Callable[[Any, Any], Any]
    fallback: Any = None  # чем обойтись, если узнать не выйдет


class Reader(ABC):
    """Читает маркет и магазин. load получает того, кто читает: у него есть market и store."""

    pages: int  # сколько страниц списка брать за один проход

    @abstractmethod
    def read(
        self, load: Callable[..., Answer | Errand], things: Iterable[Thing], desk: Desk = Desk.PAGES,
    ) -> Iterator[tuple[Thing, Answer | Exception]]:
        """Спрашивает о каждом из things. Если о чём-то узнать не вышло, вместо ответа будет ошибка."""

    def ask(self, load: Callable[..., Answer], desk: Desk = Desk.PAGES) -> Answer:
        """Один вопрос."""
        _, answer = next(self.read(lambda reader, _: load(reader), [None], desk))
        return unwrap(answer)


def unwrap(answer: Answer | Exception) -> Answer:
    if isinstance(answer, Exception):
        raise answer
    return answer


class AccountReader(Reader):
    """Читает сам аккаунт: медленно, зато без прокси. Лимит у него один на всё, поэтому какое окошко, неважно."""

    pages = 1

    def __init__(self, steam: SteamClient) -> None:
        self.steam = steam

    def read(
        self, load: Callable[..., Answer | Errand], things: Iterable[Thing], desk: Desk = Desk.PAGES,
    ) -> Iterator[tuple[Thing, Answer | Exception]]:
        for thing in things:
            answer: Any = Errand(desk, load)
            while isinstance(answer, Errand):
                errand = answer
                try:
                    answer = errand.load(self.steam, thing)
                except FAILURES as error:
                    answer = error if errand.fallback is None else errand.fallback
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
        try:
            return item.model_copy(update={'book': self.make_lot_exact(app_id, name, item.book)})
        except (TooManyRequests, ApiException):  # не каждому адресу отвечают и на это, тогда обойдёмся примерной
            return item

    def get_exact_lot(self, app_id: str, name: str) -> int:
        """Самый дешёвый лот точно, в нашей валюте."""
        return self.get_lowest_price(app_id, name, self.currency)

    def make_lot_exact(self, app_id: str, name: str, book: OrderBook) -> OrderBook:
        """Самый дешёвый лот узнаём отдельно и точно, в рублях. Заявки и продажи гостю так не отдают."""
        if not book.is_rough or not book.has_sellers:
            return book
        return book.model_copy(update={'sell_order': self.get_exact_lot(app_id, name), 'lot_error': 0})

    def search(self, *args, **kwargs) -> SearchPage:
        page = super().search(*args, **kwargs)
        return page.model_copy(update={'items': [self._accept(item) for item in page.items]})


class Guest:
    """Читает через один прокси в одном из окошек."""

    def __init__(
        self, proxy: ProxyRead, desk: Desk, adapter: ProxyAdapter, rates: Rates, stopper: Stopper, note: Callable[..., None],
        per_minute: int, save_refusal: Callable[[int, datetime | None], None],
    ) -> None:
        self.url = proxy.url
        self.desk = desk
        self.limiter = RateLimiter(min(per_minute, MOST_PER_MINUTE.get(desk, per_minute)), stopper.pause, address=f'{proxy.label} {desk}')
        session = SteamSession(limiter=self.limiter)
        session.http.mount('https://', adapter)
        session.http.trust_env = False
        session.http.proxies = {'https': proxy.url}
        session.http.headers.update({'User-Agent': NAME, 'Accept-Language': 'ru'})
        session.http.hooks['response'].append(note)
        self.market = GuestMarket(session, rates)
        self.store = SteamStore(session)
        self.failures = 0
        self.resume_at = 0.0
        self.is_refused = False
        self._save_refusal = partial(save_refusal, proxy.id)
        if desk == Desk.PAGES and proxy.refused_until:  # отказали ещё до перезапуска
            self.is_refused = True
            self.resume_at = time.monotonic() + (proxy.refused_until - datetime.now(UTC)).total_seconds()

    @property
    def is_ready(self) -> bool:
        return not self.limiter.is_quiet and time.monotonic() >= self.resume_at

    def note_success(self) -> None:
        self.failures = 0
        if self.is_refused:
            self.is_refused = False
            self._save_refusal(None)

    def note_failure(self) -> None:
        self.failures += 1
        if self.failures >= MAX_FAILURES:
            self._rest(REST)

    def note_refusal(self) -> None:
        """Steam просит не частить. В страницах он отказывает половине прокси, поэтому об этом помним и после перезапуска."""
        self._rest(RateLimiter.PENALTY)
        if self.desk == Desk.PAGES:
            self.is_refused = True
            self._save_refusal(datetime.now(UTC) + timedelta(seconds=RateLimiter.PENALTY))

    def _rest(self, seconds: float) -> None:
        self.failures, self.resume_at = 0, time.monotonic() + seconds


class GuestPool(Reader):
    """Раздаёт чтение гостям: каждый берёт следующее дело, как только Steam ему разрешит."""

    pages = 120

    def __init__(
        self, load_proxies: Callable[[], list[ProxyRead]], save_refusal: Callable[[int, datetime | None], None], currency: int,
        stopper: Stopper, note: Callable[..., None], per_minute: int,
    ) -> None:
        self.load_proxies = load_proxies
        self.save_refusal = save_refusal
        self.rates = Rates(currency)
        self.stopper = stopper
        self.note = note
        self.per_minute = per_minute  # запросов с каждого прокси в каждом окошке
        self._adapter = ProxyAdapter()  # один на всех: у одного прокси соединения на все окошки общие
        self._guests: dict[tuple[str, Desk], Guest] = {}

    def refresh(self) -> None:
        """Список прокси владелец может поменять в любую минуту, да и сами они иногда замолкают."""
        known = self._guests
        self._guests = {
            (proxy.url, desk): known.get((proxy.url, desk))
            or Guest(proxy, desk, self._adapter, self.rates, self.stopper, self.note, self.per_minute, self.save_refusal)
            for proxy in self.load_proxies() for desk in Desk
        }

    @property
    def has_proxies(self) -> bool:
        return bool(self._guests)

    def is_ready(self, desk: Desk) -> bool:
        return any(guest.desk == desk and guest.is_ready for guest in self._guests.values())

    def get_guests(self, desk: Desk) -> list[Guest]:
        """Кому в этом окошке отвечают, сначала те, кому ждать меньше."""
        ready = [guest for guest in self._guests.values() if guest.desk == desk and guest.is_ready]
        return sorted(ready, key=lambda guest: guest.limiter.ready_at)

    def read(
        self, load: Callable[..., Answer | Errand], things: Iterable[Thing], desk: Desk = Desk.PAGES,
    ) -> Iterator[tuple[Thing, Answer | Exception]]:
        """Ответы приходят в том порядке, в каком успевают гости."""
        tasks = {place: deque() for place in Desk}  # что спросить в каждом окошке: предмет, дело и какая это попытка
        tasks[desk].extend((thing, Errand(desk, load), 1) for thing in things)
        left, answers, is_over = len(tasks[desk]), queue.SimpleQueue(), threading.Event()
        crews: dict[Desk, list[threading.Thread]] = {place: [] for place in Desk}

        def work(guest: Guest) -> None:
            waiting = tasks[guest.desk]
            while not is_over.is_set() and guest.is_ready:
                try:
                    thing, errand, number = waiting.popleft()
                except IndexError:  # всё роздано, но дело может вернуться или прийти из другого окошка
                    is_over.wait(0.2)
                    continue
                try:
                    answer = errand.load(guest, thing)
                except StopRequested:
                    return
                except TooManyRequests:  # этот адрес отдыхает, дело достанется другому
                    guest.note_refusal()
                    waiting.appendleft((thing, errand, number))
                except (*FAILURES, InvalidCredentials) as error:
                    guest.note_failure()
                    if number < TRIES:
                        waiting.append((thing, errand, number + 1))
                    else:
                        failure = ApiException('Steam не отвечает гостям: %s', type(error).__name__)
                        answers.put((thing, failure if errand.fallback is None else errand.fallback))
                except Exception as error:  # ошибка в самом боте, о ней должны узнать
                    answers.put((thing, error))
                else:
                    guest.note_success()
                    if isinstance(answer, Errand):
                        tasks[answer.desk].append((thing, answer, 1))
                    else:
                        answers.put((thing, answer))

        def call(place: Desk) -> None:
            """Зовёт к окошку гостей. Если там никому не отвечают, обходимся тем, что уже знаем."""
            guests = self.get_guests(place)[:left + SPARE]
            crews[place] = [threading.Thread(target=work, args=(guest,), name='guest', daemon=True) for guest in guests]
            for thread in crews[place]:
                thread.start()
            while not guests and tasks[place]:
                thing, errand, _ = tasks[place].popleft()
                if errand.fallback is None:
                    raise ApiException('Прокси больше не отвечают')
                answers.put((thing, errand.fallback))

        try:
            while left:
                self.stopper.pause()  # торговлю могли остановить
                for place, waiting in tasks.items():
                    if waiting and not any(thread.is_alive() for thread in crews[place]):  # ещё не звали, или всем, кого позвали, отказали
                        call(place)
                try:
                    answer = answers.get(timeout=1)
                except queue.Empty:
                    continue
                left -= 1
                yield answer
        finally:
            is_over.set()
