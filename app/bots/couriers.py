import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from functools import partial

from bots.base import BaseBot
from core.telegram import IMPORTANT
from domain.links import make_url
from domain.pricing import format_rub
from schemas.settings import ParserSettings
from services.courier import APP_ID, CourierService
from services.market_item import MarketItemService
from services.price import PriceService
from steam.client import SteamClient
from steam.market import EXPENSIVE_FIRST
from steam.schemas import FoundItem, MarketLot

FILTERS = {'Quality': ['unusual'], 'Type': ['courier']}
GEMS_LIFETIME = timedelta(days=1)
RETRY_PAUSE = 30 * 60
MAX_NEWS = 5  # о стольких лотах пишем за раз, остальные видны в кабинете


class CourierBot(BaseBot):
    """Ищет в Dota 2 недорогих необычных курьеров, у которых гем внутри дороже самого лота.

    Покупает и вынимает гемы владелец: на маркете нужен именно этот лот, а молот работает только в игре.
    """

    name = 'Курьеры'

    def __init__(
        self, steam: SteamClient, prices: PriceService, items: MarketItemService, couriers: CourierService, settings: ParserSettings,
    ) -> None:
        super().__init__(steam)
        self.prices = prices
        self.items = items
        self.couriers = couriers
        self.max_price = settings.couriers_max_price
        self.lifetime = timedelta(minutes=settings.couriers_every)
        self.resume_at = 0.0
        self.is_reported = False

    def has_work(self) -> bool:
        return time.monotonic() >= self.resume_at and self._get_step() is not None

    def process(self) -> None:
        """Один шаг: список курьеров, лоты одного курьера, цена одного гема или новости."""
        self.resume_at = time.monotonic() + RETRY_PAUSE  # если шаг сорвётся, пусть пока поработают другие
        self._get_step()()
        self.resume_at = 0.0

    def _get_step(self) -> Callable[[], None] | None:
        now = datetime.now(UTC)
        if self.couriers.is_list_old(now - self.lifetime):
            return self._find_couriers
        if name := self.couriers.next_courier(now - self.lifetime):
            return partial(self._load_lots, name)
        if gem := self.couriers.next_gem(now - GEMS_LIFETIME):
            return partial(self._load_gem, gem)
        return None if self.is_reported else self._report

    def _find_couriers(self) -> None:
        found: list[FoundItem] = []
        while True:
            page = self.steam.market.search(APP_ID, len(found), FILTERS, EXPENSIVE_FIRST, self.max_price)
            found += page.items
            if not page.items or len(found) >= page.total:
                break
        self.couriers.save_list(found)

    def _load_lots(self, name: str) -> None:
        self.couriers.mark_checked(name)
        self.is_reported = False
        with self.patience.attempt(name):
            lots: list[MarketLot] = []
            while True:
                page = self.steam.market.get_market_lots(APP_ID, name, len(lots), self.max_price)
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
            self.items.save_history(APP_ID, name, history)

    def _report(self) -> None:
        """О каждом выгодном лоте пишем один раз."""
        self.is_reported = True
        deals = self.couriers.get_deals(self.items.get_wallet())
        news = [deal for deal in deals if deal.profit > 0 and not deal.lot.is_announced]
        for deal in news[:MAX_NEWS]:
            lot, url = deal.lot, make_url(APP_ID, deal.lot.courier, deal.lot.listing_id)
            self.log.info(
                '%s за %s, внутри %s. Чистыми %s: %s',
                lot.courier, format_rub(lot.price), ' и '.join(lot.gems), format_rub(deal.profit), url, extra=IMPORTANT,
            )
        self.couriers.mark_announced(news)
