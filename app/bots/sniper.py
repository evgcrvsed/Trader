import random
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime

from bots.base import BaseBot
from schemas.settings import SniperSettings
from domain.pricing import calc_kf, format_rub
from domain.rules import get_reject_reason
from schemas.sniper_item import NO_ORDER, ItemStatus, SniperItemRead
from services.sniper_item import SniperItemService
from steam.client import SteamClient
from steam.models import Currency, GameOptions
from steam.schemas import NO_SELLERS, OrderBook

PROGRESS_STEP = 50
LIMIT_REACHED = 'лимит заявок'


class OrderbookCurrencyError(Exception):
    """Стакан пришёл в чужой валюте — считать по нему цены нельзя."""


@dataclass
class MarketState:
    """Что сейчас наше на маркете и в инвентаре. Живёт один проход."""

    buy_order_ids: set[str]
    names_on_sale: set[str]
    orders_count: int
    inventory: dict[str, set[str]] = field(default_factory=dict)


class SniperBot(BaseBot):
    """Держит заявки на покупку предметов с большим спредом."""

    name = 'Снайпер'

    def __init__(self, steam: SteamClient, items: SniperItemService, settings: SniperSettings) -> None:
        super().__init__(steam)
        self.items = items
        self.settings = settings

    def process(self) -> None:
        queue = self.items.get_queue()
        buy_orders = self.steam.market.get_my_market_listings().buy_orders
        sell_listings = self.steam.market.get_my_market_listings().sell_listings
        market = MarketState(
            buy_order_ids=set(buy_orders),
            names_on_sale={lot.market_hash_name for lot in sell_listings.values()},
            orders_count=len(buy_orders),
        )
        self.log.info('Начинаю проход: предметов в очереди %d, заявок %d', len(queue), market.orders_count)

        results: Counter[str] = Counter()
        for number, item in enumerate(queue, start=1):
            result = self._process_item(item, market)
            results[result] += 1

            if result == LIMIT_REACHED:
                self.log.info('Заявок уже %d, это лимит: дошёл до %d из %d', market.orders_count, number, len(queue))
                break
            if number % PROGRESS_STEP == 0:
                self.log.info('Проверил %d из %d, заявок %d', number, len(queue), market.orders_count)

        summary = ', '.join(f'{result} {count}' for result, count in results.most_common())
        self.log.info('Проход закончен: %s', summary or 'очередь пуста')

    def _process_item(self, item: SniperItemRead, market: MarketState) -> str:
        """Проверяет один предмет и возвращает, чем это кончилось."""
        if item.status == ItemStatus.AFK:
            self.items.move_to_trash(item)
            return 'в трэш'

        if item.status == ItemStatus.LISTING and item.buy_order_id not in market.buy_order_ids:
            self.log.debug('%s: заявки %s больше нет', item.name, item.buy_order_id)
            self._forget_order(item)

        if item.status == ItemStatus.IDLE and self._is_owned(item, market):
            return 'уже есть'

        prices = self._load_prices(item)
        time.sleep(random.uniform(4, 6))

        if reject_reason := self._check_prices(item, prices):
            self._cancel_order(item)
            item.status = ItemStatus.AFK
            item.buy_order_id = NO_ORDER
            self.items.save(item)
            self.log.info('%s: не подходит, %s', item.name, reject_reason)
            return 'не подошёл'

        outbid_price = None
        if item.status == ItemStatus.LISTING:
            if item.buy_order >= prices.buy_order:
                return 'заявка первая'
            outbid_price = item.buy_order
            self._cancel_order(item)
            market.orders_count -= 1
            self._forget_order(item)

        if market.orders_count >= self.settings.max_buy_orders:
            return LIMIT_REACHED

        return self._place_order(item, prices, outbid_price, market)

    def _is_owned(self, item: SniperItemRead, market: MarketState) -> bool:
        if item.name in market.names_on_sale:
            return True

        if item.game_id not in market.inventory:
            inventory = self.steam.get_my_inventory(GameOptions.by_app_id(item.game_id))
            market.inventory[item.game_id] = {owned.market_hash_name for owned in inventory}
        return item.name in market.inventory[item.game_id]

    def _load_prices(self, item: SniperItemRead) -> OrderBook | None:
        try:
            if item.item_nameid:
                return self.steam.market.get_orders_by_nameid(item.item_nameid)
            prices = self.steam.market.get_orders_by_url(item.url)
        except Exception as error:
            self.log.warning('%s: не узнал цены (%s)', item.name, error)
            return None

        if prices.currency != Currency.RUB:  # дело не в предмете: бот считает не в той валюте, тормозим
            raise OrderbookCurrencyError(f'стакан в валюте {prices.currency}, а не {Currency.RUB.value} (RUB): {item.url}')
        return prices

    def _check_prices(self, item: SniperItemRead, prices: OrderBook | None) -> str | None:
        """Запоминает цены и возвращает причину отказа, если предмет не подходит."""
        item.checked_at = datetime.now(UTC)
        item.market_buy = prices.buy_order if prices else None
        item.market_sell = prices.sell_order if prices else None
        item.kf = calc_kf(prices.buy_order, prices.sell_order) if prices else 0
        self.items.save(item)

        if prices is None:
            return 'цены не загрузились'
        return get_reject_reason(prices, item.kf, self.settings)

    def _place_order(
        self, item: SniperItemRead, prices: OrderBook, outbid_price: int | None, market: MarketState,
    ) -> str:
        price = prices.buy_order + 1
        order = self.steam.market.create_buy_order(item.name, price, GameOptions.by_app_id(item.game_id))
        if order.success != 1:
            self.log.error('%s: Steam не принял заявку (success %d): %s', item.name, order.success, order.message)
            return 'ошибка'

        item.status = ItemStatus.LISTING
        item.buy_order_id = order.order_id
        item.buy_order = price
        self.items.save(item)
        market.orders_count += 1

        if outbid_price is not None:
            self.log.info('%s: перебили, поднял заявку %s -> %s', item.name, format_rub(outbid_price), format_rub(price))
            return 'поднял заявку'

        selling = 'никто не продаёт' if prices.sell_order == NO_SELLERS else f'продают от {format_rub(prices.sell_order)}'
        self.log.info('%s: заявка %s, %s, спред %g%%', item.name, format_rub(price), selling, item.kf)
        return 'выставил заявку'

    def _cancel_order(self, item: SniperItemRead) -> None:
        try:
            self.steam.market.cancel_buy_order(item.buy_order_id)
        except Exception as error:
            if item.buy_order_id != NO_ORDER:
                self.log.warning('%s: заявка не снялась (%s)', item.name, error)

    def _forget_order(self, item: SniperItemRead) -> None:
        item.status = ItemStatus.IDLE
        item.buy_order_id = NO_ORDER
        self.items.save(item)
