import time
from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from functools import partial
from itertools import count
from typing import Any

from bots.base import BaseBot
from core.steam_tools import SteamToolsError, get_card_averages
from core.telegram import IMPORTANT
from domain.bargains import STEAM, Bargain, choose_to_buy
from domain.pricing import format_rub
from schemas.bargain import SaleState
from schemas.market_item import ItemKey
from schemas.settings import BargainSettings
from services.bargain import BargainService
from services.market_item import MarketItemService
from services.price import PriceService
from services.purchase import PurchaseService
from services.settings import SettingsService
from steam.client import SteamClient
from steam.exceptions import ApiException, PurchaseRefused, PurchaseUnclear, TooManyRequests
from steam.market import BY_NAME
from steam.models import Currency
from steam.readers import AccountReader, Desk, Reader, unwrap
from steam.schemas import FoundItem, ItemPage, Offer, SearchPage
from steam.store import SteamStore

STORE_PAUSE = 3  # секунд между страницами магазина
GAMES_AT_ONCE = 100  # карточки стольких игр маркет показывает одним списком, это около двадцати запросов
CARDS_AT_ONCE = 30  # столько карточек на странице маркета
DETAILS_AT_ONCE = 100
FRESH_TIME = timedelta(hours=1)  # перед покупкой цены карточек узнаём заново: за три дня они могли и упасть
RETRY_PAUSE = 30 * 60
# Обычные карточки: без значков, фонов и блестящих карточек
CARDS = {'item_class': ['item_class_2'], 'cardborder': ['cardborder_0']}


class BargainBot(BaseBot):
    """Ищет на распродаже Steam игры, карточки из которых стоят дороже самой игры. Если владелец разрешил, сам их и покупает."""

    name = 'Распродажа'
    desk = Desk.PAGES  # без чего ему не работать

    def __init__(
        self, steam: SteamClient, reader: Reader, items: MarketItemService, bargains: BargainService, purchases: PurchaseService,
        settings: BargainSettings, pause: Callable[[float], None],
    ) -> None:
        super().__init__(steam)
        self.reader = reader
        self.items = items
        self.bargains = bargains
        self.purchases = purchases
        self.settings = settings
        self.pause = pause
        self.memory = SettingsService()
        self.lifetime = timedelta(hours=settings.every)
        self.resume_at = 0.0
        self.refused: set[str] = set()  # эти игры Steam не продал, второй раз не пробуем
        self.is_warned = False  # уже сказали, почему сами не покупаем

    def has_work(self) -> bool:
        return time.monotonic() >= self.resume_at and self._get_step() is not None

    def process(self) -> None:
        """Один шаг: список скидок, цены карточек, продажи карточек самых многообещающих игр или покупка одной из них."""
        self.resume_at = time.monotonic() + RETRY_PAUSE  # если шаг сорвётся, пусть пока поработают другие
        step = self._get_step()
        if step is None or step() is not False:  # дела могло уже и не стать: покупку успел сделать владелец
            self.resume_at = 0.0
        state = self.memory.get_sale()
        if not state.is_told and self._get_search_step() is None:
            self._announce()
            self.memory.save_sale(state.model_copy(update={'is_told': True}))

    def _get_step(self) -> Callable[[], bool | None] | None:
        """Что делать дальше. Шаг, который вернул False, не удался: повторять его сразу незачем."""
        return self._get_search_step() or (self._get_buying_step() if self.settings.buy else None)

    def _get_buying_step(self) -> Callable[[], bool | None] | None:
        """Сначала игры, где рубль принесёт больше, и пока хватает денег на неделю."""
        if reason := self.purchases.get_doubt():
            if not self.is_warned:
                self.log.warning(*reason)
            self.is_warned = True
            return None
        self.is_warned = False
        money = self.purchases.get_allowance(self.settings.week_limit)
        good = [bargain for bargain in self.bargains.get_recommended(self.settings) if bargain.offer.id not in self.refused]
        bargain = next(iter(choose_to_buy(good, money)), None)
        if bargain is None:
            return None
        cards = {card.card.name for game in bargain.games for card in game.cards}
        old = cards - self.items.get_with_sales(STEAM, datetime.now(UTC) - FRESH_TIME)
        return partial(self._check_cards, sorted(old)) if old else partial(self._buy, bargain)

    def _get_search_step(self) -> Callable[[], None] | None:
        max_price = self.settings.max_price
        if self.bargains.is_list_old(datetime.now(UTC) - self.lifetime, max_price):
            return self._load_offers
        if games := self.bargains.get_unknown_games(max_price, GAMES_AT_ONCE * (self.reader.pages // 4 or 1)):
            return partial(self._load_cards, games)
        if cards := self.bargains.get_unchecked_cards(max_price, self.settings.min_profit, CARDS_AT_ONCE * self.reader.pages):
            return partial(self._check_cards, cards)
        return None

    def _load_offers(self) -> None:
        self.show('Смотрю, какие игры у тебя уже есть')
        self.bargains.save_owned(self.steam.store.get_owned_games())
        offers: list[Offer] = []
        size = SteamStore.PAGE_SIZE
        start, total = 0, size
        while start < total:
            if start and isinstance(self.reader, AccountReader):
                self.pause(STORE_PAUSE)
            self.show('Читаю, на какие игры скидка', number=start, total=total if start else 0)
            starts = range(start, min(total, start + size * self.reader.pages), size)
            answers = self.reader.read(lambda reader, start: reader.store.get_discounts(start), starts, Desk.STORE)
            pages = [unwrap(page) for _, page in answers]
            offers += [offer for page in pages for offer in page.offers if 0 < offer.price <= self.settings.max_price]
            start, total = starts[-1] + size, pages[0].total
            if not total:  # скидки в Steam есть всегда. Поверить пустому ответу значит забыть всё, что нашли
                raise ApiException('Магазин Steam отдал пустой список скидок')
            # Список идёт от дешёвых к дорогим, но отдельные строки Steam ставит не на место
            if all(offer.price > self.settings.max_price for page in pages for offer in page.offers):
                break
        self.bargains.save_offers(self._add_details(offers), self.settings.max_price)
        self._load_averages()
        self.memory.save_sale(SaleState(read_at=datetime.now(UTC), max_price=self.settings.max_price, is_told=False))
        self.log.info('Игр и наборов со скидкой не дороже %s: %d', format_rub(self.settings.max_price), len(offers))

    def _add_details(self, offers: list[Offer]) -> list[Offer]:
        """Добавляет, до какого времени скидка и как положить игру в корзину. Не узнали — не страшно, покажем и так.

        Убирает игры, внутри которых что-то продают. Многие из них Steam считает бесплатными, хоть они и стоят денег: карточки
        там дают за траты в самой игре, а за покупку не выпадет ни одной.
        """
        details: dict[str, dict[str, Any]] = {}
        ids = list(dict.fromkeys([offer.id for offer in offers] + [f'app/{app_id}' for offer in offers for app_id in offer.app_ids]))
        parts = [ids[start:start + DETAILS_AT_ONCE] for start in range(0, len(ids), DETAILS_AT_ONCE)]
        with suppress(ApiException, TooManyRequests):
            for _, answer in self.reader.read(lambda reader, part: reader.store.get_details(part), parts, Desk.STORE):
                if not isinstance(answer, Exception):
                    details |= answer
        if not details:
            return offers
        fitting = {offer_id for offer_id, known in details.items() if not known.pop('has_purchases')}
        full = [
            offer.model_copy(update=details.get(offer.id, {}) | {'app_ids': [app_id for app_id in offer.app_ids if f'app/{app_id}' in fitting]})
            for offer in offers
        ]
        return [offer for offer in full if offer.app_ids]

    def _load_averages(self) -> None:
        """По примерным ценам сразу видно, каких игр на маркете проверять не стоит. Не узнали их — проверим все."""
        self.show('Беру примерные цены карточек на steam.tools')
        try:
            self.bargains.save_averages(get_card_averages(Currency.RUB.name))
        except SteamToolsError:
            self.log.info('steam.tools не ответил, узнаю цены карточек у самого маркета')

    def _load_cards(self, games: list[str]) -> None:
        """Цены лотов. Маркет показывает карточки ста игр одним списком, по тридцать на странице."""
        groups = [games[start:start + GAMES_AT_ONCE] for start in range(0, len(games), GAMES_AT_ONCE)]
        found: list[FoundItem] = []
        rest: list[tuple[int, int]] = []  # какие страницы каких списков ещё не прочитали

        def load(reader: Any, page: tuple[int, int]) -> SearchPage:
            group, start = page
            self.show('Узнаю цены карточек', number=len(found), total=len(found) + len(rest) * CARDS_AT_ONCE)
            filters = CARDS | {'Game': [f'app_{app_id}' for app_id in groups[group]]}
            return reader.market.search(STEAM, start, filters, BY_NAME)

        for (group, _), answer in self.reader.read(load, [(group, 0) for group in range(len(groups))]):
            page = unwrap(answer)
            found += page.items
            rest += [(group, start) for start in range(CARDS_AT_ONCE, page.total, CARDS_AT_ONCE)]
        for _, answer in self.reader.read(load, rest):
            found += unwrap(answer).items
        self.bargains.save_cards(games, found, Currency.RUB)
        known, every = self.bargains.get_counts(self.settings.max_price)
        self.log.info('Понятно, окупятся ли карточками, по играм: %d из %d', known, every)

    def _check_cards(self, names: list[str]) -> None:
        """Просить за карточку могут сколько угодно, поэтому смотрим, почём её на самом деле покупают."""
        number = count(1)

        def load(reader: Any, name: str) -> ItemPage:
            self.show('Смотрю, как покупают карточку', item=ItemKey(STEAM, name), number=next(number), total=len(names))
            return reader.market.get_item(STEAM, name)

        for name, answer in self.reader.read(load, names):
            self.items.mark_checked(STEAM, name)
            with self.patience.attempt(name):
                page = unwrap(answer)
                PriceService.save(STEAM, name, page.book)
                self.items.save_history(STEAM, name, page.history, page.book)

    def _buy(self, bargain: Bargain) -> bool:
        offer = bargain.offer
        self.show('Покупаю %s за %s', offer.name, format_rub(offer.price))
        try:
            self.purchases.buy(self.steam, offer, is_auto=True)
        except (PurchaseRefused, PurchaseUnclear) as error:
            self.refused.add(offer.id)
            self.log.warning('%s: купить не вышло. %s', offer.name, error)
            return False
        self.log.info('Купил %s за %s, карточек придёт примерно на %s', offer.name, format_rub(offer.price), format_rub(bargain.income), extra=IMPORTANT)
        return True

    def _announce(self) -> None:
        good = self.bargains.get_recommended(self.settings)
        if not good:
            self.log.info('Распродажу просмотрел, игр, которые окупятся карточками, не нашёл')
            return
        best = good[0]
        self.log.info(
            'Карточками окупятся игр: %d. Лучшая: %s за %s, карточек примерно на %s',
            len(good), best.offer.name, format_rub(best.offer.price), format_rub(best.income), extra=IMPORTANT,
        )
