import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from functools import partial

from bots.base import BaseBot
from core.control import StopRequested
from core.language import tr
from core.telegram import IMPORTANT
from domain.couriers import CourierDeal
from domain.links import make_url
from domain.pricing import format_rub
from schemas.market_item import ItemKey
from schemas.settings import ParserSettings
from services.courier import APP_ID, CourierService
from services.market_item import MarketItemService
from services.price import PriceService
from steam.client import SteamClient
from steam.exceptions import InvalidCredentials
from steam.market import EXPENSIVE_FIRST
from steam.schemas import FoundItem, MarketLot, PurchaseResult

FILTERS = {'Quality': ['unusual'], 'Type': ['courier']}
GEMS_LIFETIME = timedelta(days=1)
RETRY_PAUSE = 30 * 60
MAX_NEWS = 5  # о стольких лотах пишем за раз, остальные видны в кабинете
CONFIRM_ATTEMPTS = 3


class CourierBot(BaseBot):
    """Ищет в Dota 2 недорогих необычных курьеров, у которых гем внутри дороже самого лота, и может сам их купить.

    Гемы вынимает владелец молотом в игре, а продаёт их потом продавец.
    """

    name = 'Курьеры'

    def __init__(
        self, steam: SteamClient, prices: PriceService, items: MarketItemService, couriers: CourierService, settings: ParserSettings,
    ) -> None:
        super().__init__(steam)
        self.prices = prices
        self.items = items
        self.couriers = couriers
        self.settings = settings
        self.lifetime = timedelta(minutes=settings.couriers_every)
        self.resume_at = 0.0
        self.tried: set[str] = set()  # эти лоты уже пробовали купить

    def has_work(self) -> bool:
        return time.monotonic() >= self.resume_at and self._get_step() is not None

    def process(self) -> None:
        """Один шаг: список курьеров, лоты одного курьера или цена одного гема. Выгодные лоты берём сразу."""
        self.resume_at = time.monotonic() + RETRY_PAUSE  # если шаг сорвётся, пусть пока поработают другие
        self._get_step()()
        good = [deal for deal in self.couriers.get_deals(self.items.get_wallet()) if deal.profit > 0]
        self._announce(good)
        if self.settings.couriers_buy:
            self._buy_best(good)
        self.resume_at = 0.0

    def _get_step(self) -> Callable[[], None] | None:
        now = datetime.now(UTC)
        if self.couriers.is_list_old(now - self.lifetime):
            return self._find_couriers
        if name := self.couriers.next_courier(now - self.lifetime):
            return partial(self._load_lots, name)
        if gem := self.couriers.next_gem(now - GEMS_LIFETIME):
            return partial(self._load_gem, gem)
        return None

    def _find_couriers(self) -> None:
        self.show('Ищу необычных курьеров')
        found: list[FoundItem] = []
        while True:
            page = self.steam.market.search(APP_ID, len(found), FILTERS, EXPENSIVE_FIRST, self.settings.couriers_max_price)
            found += page.items
            if not page.items or len(found) >= page.total:
                break
        self.couriers.save_list(found)

    def _load_lots(self, name: str) -> None:
        self.show('Смотрю, какие гемы внутри', item=ItemKey(APP_ID, name), look=self.couriers.get_look(name))
        self.couriers.mark_checked(name)
        with self.patience.attempt(name):
            lots: list[MarketLot] = []
            while True:
                page = self.steam.market.get_market_lots(APP_ID, name, len(lots), self.settings.couriers_max_price)
                lots += page.lots
                if not page.lots or len(lots) >= page.total:
                    break
            self.couriers.save_lots(name, lots)

    def _load_gem(self, name: str) -> None:
        self.show('Узнаю цену гема', item=ItemKey(APP_ID, name))
        self.items.mark_checked(APP_ID, name)
        with self.patience.attempt(name):
            page = self.steam.market.get_item(APP_ID, name)
            self.prices.save(APP_ID, name, page.book)
            self.items.save_history(APP_ID, name, page.history, page.book)

    def _announce(self, deals: list[CourierDeal]) -> None:
        """О каждом выгодном лоте пишем один раз."""
        news = [deal for deal in deals if not deal.lot.is_announced]
        for deal in news[:MAX_NEWS]:
            lot, url = deal.lot, make_url(APP_ID, deal.lot.courier, deal.lot.listing_id)
            self.log.info(
                '%s за %s, внутри %s. Чистыми %s: %s',
                lot.courier, format_rub(lot.price), tr(' и ').join(lot.gems), format_rub(deal.profit), url, extra=IMPORTANT,
            )
        if news:
            self.couriers.mark_announced(news)

    def _buy_best(self, deals: list[CourierDeal]) -> None:
        """Покупает самый выгодный лот, если день ещё позволяет. Перед этим заново узнаёт цену гема и баланс."""
        deals = [deal for deal in deals if self._is_worth_buying(deal) and deal.lot.listing_id not in self.tried]
        if not deals or self.couriers.count_bought(datetime.now(UTC) - timedelta(days=1)) >= self.settings.couriers_per_day:
            return
        lot = deals[0].lot
        self._load_gem(deals[0].best_gem.name)
        deal = next((deal for deal in self.couriers.get_deals(self.items.get_wallet()) if deal.lot.listing_id == lot.listing_id), None)
        if deal is None or not self._is_worth_buying(deal):
            return
        wallet = self.steam.get_wallet_info()
        if wallet is None:
            raise InvalidCredentials('Вход больше не действует')
        self.tried.add(lot.listing_id)
        if lot.price > wallet.balance:
            self.log.info('%s за %s: на балансе только %s', lot.courier, format_rub(lot.price), format_rub(wallet.balance), extra=IMPORTANT)
            return

        look = self.couriers.get_look(lot.courier)
        self.show('Покупаю за %s', format_rub(lot.price), item=ItemKey(APP_ID, lot.courier), look=look)
        self.couriers.add_bought(lot)
        try:
            result = self._pay(lot.listing_id, lot.price, lot.fee)  # если тут оборвётся связь, запись о покупке останется
        except StopRequested:  # а если остановили торговлю, пока ждали своей очереди, то покупки не было
            self.couriers.delete_bought(lot.listing_id)
            raise
        if not result.is_bought:
            self.couriers.delete_bought(lot.listing_id)
            self.log.info('%s: купить не вышло. %s', lot.courier, result.message or 'Причину Steam не назвал', extra=IMPORTANT)
            return
        self.log.info(
            'Купил %s за %s. Вынь %s, дальше бот продаст сам',
            lot.courier, format_rub(lot.price), tr(' и ').join(lot.gems), extra=IMPORTANT,
        )

    def _is_worth_buying(self, deal: CourierDeal) -> bool:
        return deal.hammer > 0 and deal.margin >= self.settings.couriers_min_margin

    def _pay(self, listing_id: str, price: int, fee: int) -> PurchaseResult:
        """Steam может попросить подтвердить покупку в Steam Guard и повторить запрос."""
        result = self.steam.market.buy_lot(listing_id, price, fee)
        for _ in range(CONFIRM_ATTEMPTS):
            if result.is_bought or not result.confirmation_id:
                break
            self.steam.confirmations.confirm_purchase(result.confirmation_id)
            result = self.steam.market.buy_lot(listing_id, price, fee, result.confirmation_id)
        return result
