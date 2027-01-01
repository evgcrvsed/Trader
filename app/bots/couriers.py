import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from functools import partial

from bots.base import BaseBot
from core.telegram import IMPORTANT
from domain.pricing import format_rub
from domain.sales import summarize
from services.courier import APP_ID, CourierService
from services.market_item import MarketItemService
from services.price import PriceService
from steam.client import SteamClient
from steam.market import EXPENSIVE_FIRST
from steam.schemas import FoundItem, MarketLot

FILTERS = {'Quality': ['unusual'], 'Type': ['courier']}
LOTS_LIFETIME = timedelta(hours=6)  # выгодных курьеров быстро разбирают
GEMS_LIFETIME = timedelta(days=1)
RETRY_PAUSE = 30 * 60


class CourierBot(BaseBot):
    """Ищет в Dota 2 необычных курьеров, у которых гем внутри дороже самого лота.

    Покупает и вынимает гемы владелец: на маркете нужен именно этот лот, а молот работает только в игре.
    """

    name = 'Курьеры'

    def __init__(self, steam: SteamClient, prices: PriceService, items: MarketItemService, couriers: CourierService) -> None:
        super().__init__(steam)
        self.prices = prices
        self.items = items
        self.couriers = couriers
        self.resume_at = 0.0
        self.is_reported = True

    def has_work(self) -> bool:
        return time.monotonic() >= self.resume_at and self._get_step() is not None

    def process(self) -> None:
        """Один шаг: список курьеров, лоты одного курьера, цена одного гема или итог."""
        self.resume_at = time.monotonic() + RETRY_PAUSE  # если шаг сорвётся, пусть пока поработают другие
        self._get_step()()
        self.resume_at = 0.0

    def _get_step(self) -> Callable[[], None] | None:
        now = datetime.now(UTC)
        if self.couriers.is_list_old(now - LOTS_LIFETIME):
            return self._find_couriers
        if name := self.couriers.next_courier(now - LOTS_LIFETIME):
            return partial(self._load_lots, name)
        if gem := self.couriers.next_gem(now - GEMS_LIFETIME):
            return partial(self._load_gem, gem)
        return None if self.is_reported else self._report

    def _find_couriers(self) -> None:
        found: list[FoundItem] = []
        while True:
            page = self.steam.market.search(APP_ID, len(found), FILTERS, EXPENSIVE_FIRST)
            found += page.items
            if not page.items or len(found) >= page.total:
                break
        self.couriers.save_list(found)
        self.log.info('Необычных курьеров на маркете: %d, смотрю гемы в каждом лоте', len(found))

    def _load_lots(self, name: str) -> None:
        self.couriers.mark_checked(name)
        self.is_reported = False
        with self.patience.attempt(name):
            lots: list[MarketLot] = []
            while True:
                page = self.steam.market.get_market_lots(APP_ID, name, len(lots))
                lots += page.lots
                if not page.lots or len(lots) >= page.total:
                    break
            self.couriers.save_lots(name, lots)

    def _load_gem(self, name: str) -> None:
        self.items.mark_checked(APP_ID, name)
        self.is_reported = False
        with self.patience.attempt(name):
            book, history = self.steam.market.get_item(APP_ID, name)
            self.prices.save(APP_ID, name, book)
            self.items.save_sales(APP_ID, name, summarize(history.points, datetime.now(UTC)))

    def _report(self) -> None:
        self.is_reported = True
        deals = self.couriers.get_deals(self.items.get_wallet())
        good = [deal for deal in deals if deal.profit > 0]
        self.log.info('Проверил лотов: %d, выгодных: %d', len(deals), len(good))
        if good:
            lot = good[0].lot
            profit = format_rub(good[0].profit)
            self.log.info('Лучший курьер: %s за %s, чистыми %s', lot.courier, format_rub(lot.price), profit, extra=IMPORTANT)
