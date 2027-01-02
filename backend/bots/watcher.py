import time
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from itertools import count
from typing import Any

from bots.base import BaseBot
from bots.buyer import BuyerBot
from domain.flips import estimate
from domain.orders import is_good, is_worth_checking
from schemas.market_item import ItemKey, MarketItemRead
from schemas.order import OrderRead
from services.market_item import MarketItemService
from services.order import GRACE, OrderService
from services.settings import SettingsService
from steam.client import SteamClient
from steam.readers import Desk, Errand, Reader
from steam.schemas import OrderBook

EVERY = timedelta(hours=1)
RESERVE_EVERY = timedelta(hours=3)
RETRY_PAUSE = 30 * 60
PRECISION = 0.05  # от цены заявки: с большей погрешностью взгляд через прокси точную проверку не заменяет


def is_precise(book: OrderBook, price: int) -> bool:
    """Достаточно ли точно видна цена, по которой купленное потом продадим."""
    return book.lot_error <= price * PRECISION


class WatcherBot(BaseBot):
    """Присматривает за предметами, на которые стоят заявки: через прокси все полторы тысячи видно за пару минут.

    Цены там примерные, поэтому сам он ничего не решает, а только говорит закупке, где что-то изменилось.
    """

    name = BuyerBot.name  # для владельца это часть закупки
    desk = Desk.BOOKS  # без чего ему не работать

    def __init__(
        self, steam: SteamClient, reader: Reader, items: MarketItemService, orders: OrderService, settings: SettingsService,
    ) -> None:
        super().__init__(steam)
        self.reader = reader
        self.items = items
        self.orders = orders
        self.settings = settings
        self.memory = BuyerBot.get_memory(orders.account_id)
        self.asked: dict[ItemKey, datetime] = {}  # о ком уже спрашивали, пусть Steam и не ответил
        self.reserve_at = datetime.min.replace(tzinfo=UTC)  # когда снова смотреть на те, где первое место стоило слишком дорого
        self.resume_at = 0.0

    def has_work(self) -> bool:
        if time.monotonic() < self.resume_at or not self.settings.get_trade().buyer.is_on:
            return False
        return datetime.now(UTC) >= self.reserve_at or bool(self._get_unseen())

    def process(self) -> None:
        self.resume_at = time.monotonic() + RETRY_PAUSE  # если сорвётся, пусть пока поработают другие
        if orders := self._get_unseen():
            self._look_at_orders(orders)
        else:
            self._look_at_reserve()
            self.reserve_at = datetime.now(UTC) + RESERVE_EVERY
        self.resume_at = 0.0

    def _look_at_orders(self, orders: list[OrderRead]) -> None:
        items, wallet, min_profit = self._get_items(orders), self.items.get_wallet(), self.settings.get_trade().buyer.min_profit
        number = count(1)

        def load(reader: Any, order: OrderRead) -> OrderBook | Errand | None:
            self.show('Смотрю, не изменились ли цены у заявок', item=order.key, number=next(number), total=len(orders))
            book = reader.market.get_order_book(*order.key)
            if book is None or is_precise(book, order.price):
                return book
            return Errand(Desk.PRICES, lambda reader, order: reader.market.make_lot_exact(*order.key, book), fallback=book)

        changed = 0
        for order, book in self.reader.read(load, orders, Desk.BOOKS):
            self.asked[order.key] = datetime.now(UTC)
            item = items.get(order.key)
            if not isinstance(book, OrderBook) or item is None:
                continue
            if is_worth_checking(order.price, item, book, wallet, min_profit):
                self.memory.doubts.add(order.key)
                changed += 1
            if is_precise(book, order.price) and book.near_count <= 1:  # иначе рядом чужая, и кто из них выше, отсюда не видно
                self.memory.seen[order.key] = datetime.now(UTC)
        self.log.info('Через прокси просмотрел заявок: %d, точную цену узнаю у %d', len(orders), changed)

    def _look_at_reserve(self) -> None:
        """Где первое место стоило слишком дорого, чужую заявку могли уже исполнить или снять."""
        wallet, settings = self.items.get_wallet(), self.settings.get_trade().buyer
        standing = {order.key for order in self.orders.get_standing()}
        items = [item for item in self.items.get_candidates(None if settings.everywhere else settings.games, is_open=False)
                 if item.key not in standing]
        reserve = [item for item in items if not (flip := estimate(item, wallet)).is_first and flip.cost <= settings.max_price]
        # Место дешевле не станет, если вещь не окупается и при самой низкой заявке
        reserve = [item for item in reserve if is_good(estimate(item.model_copy(update={'buy_order': 0}), wallet))]
        number, freed = count(1), 0

        def load(reader: Any, item: MarketItemRead) -> OrderBook | None:
            self.show('Смотрю, не освободилось ли первое место', item=item.key, number=next(number), total=len(reserve))
            return reader.market.get_order_book(*item.key)

        for item, book in self.reader.read(load, reserve, Desk.BOOKS):
            if not isinstance(book, OrderBook):
                continue
            best = book.buy_order + book.order_error // 2  # пересчитанная заявка всегда чуть ниже настоящей
            if is_good(estimate(item.model_copy(update={'buy_order': best, 'sell_order': book.sell_order}), wallet)):
                self.memory.doubts.add(item.key)
                freed += 1
        if reserve:
            self.log.info('Первое место было слишком дорогим у предметов: %d, похоже, освободилось у %d', len(reserve), freed)

    def _get_unseen(self) -> list[OrderRead]:
        """Заявки, на которые давно не смотрели. Только что поставленную гости могут ещё не видеть."""
        now = datetime.now(UTC)
        return [
            order for order in self.orders.get_standing()
            if order.order_id and order.placed_at < now - GRACE and self.asked.get(order.key, now - 2 * EVERY) < now - EVERY
        ]

    def _get_items(self, orders: list[OrderRead]) -> dict[ItemKey, MarketItemRead]:
        """Предметы с точной ценой. Где её ещё нет, закупка и так узнает её сама."""
        names: dict[str, list[str]] = defaultdict(list)
        for order in orders:
            names[order.app_id].append(order.name)
        found = [item for app_id, group in names.items() for item in self.items.get_priced(app_id, group)]
        return {item.key: item for item in found if not item.is_rough}
