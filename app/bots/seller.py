import time
from collections import Counter

from bots.base import BaseBot
from core.config import SellerSettings
from domain.pricing import format_rub, get_seller_price
from schemas.ignored_item import IgnoredItemCreate
from services.ignored_item import IgnoredItemService
from steam.client import SteamClient
from steam.models import Game, GameOptions
from steam.schemas import InventoryItem, SellListing, WalletInfo

REQUEST_PAUSE = 5
INVENTORY_PAUSE = 15
GAMES = (GameOptions.STEAM, GameOptions.TF2, GameOptions.DOTA2, GameOptions.DST, GameOptions.RUST)


class SellerBot(BaseBot):
    """Снимает лоты, которые перебили по цене, и выставляет предметы из инвентаря."""

    name = 'Продавец'

    def __init__(
        self, steam: SteamClient, wallet: WalletInfo, ignored_items: IgnoredItemService, settings: SellerSettings,
    ) -> None:
        super().__init__(steam)
        self.wallet = wallet
        self.ignored_items = ignored_items
        self.settings = settings

    def process(self) -> None:
        on_sale = self._remove_outbid_lots()
        self._sell_inventory(on_sale)

    def _remove_outbid_lots(self) -> Counter[str]:
        """Возвращает, сколько лотов каждого предмета осталось на маркете."""
        lots = self.steam.market.get_my_market_listings().sell_listings
        self.log.info('Проверяю цены своих лотов: %d', len(lots))
        on_sale = Counter(lot.market_hash_name for lot in lots.values())
        cheapest: set[str] = set()
        outbid: set[str] = set()

        for lot in lots.values():
            name = lot.market_hash_name
            if name in cheapest:
                continue

            market_price = 0 if name in outbid else self._load_lot_price(lot)
            if market_price is None:
                continue

            my_price = lot.price
            if market_price > self.settings.min_price and my_price <= market_price:
                cheapest.add(name)
                self.log.debug('%s: наш лот %s самый дешёвый', name, format_rub(my_price))
                continue

            if name in outbid:
                self.log.info('%s: снимаю ещё один лот', name)
            else:
                self.log.info('%s: снимаю лот %s, на маркете %s', name, format_rub(my_price), format_rub(market_price))
            outbid.add(name)
            if self._cancel_lot(lot):
                on_sale[name] -= 1

        self.log.info('Лоты проверены, осталось %d', on_sale.total())
        return on_sale

    def _load_lot_price(self, lot: SellListing) -> int | None:
        name = lot.market_hash_name
        try:
            price = self.steam.market.get_lowest_price(lot.app_id, lot.context_id, name)
        except Exception as error:
            self.log.warning('%s: не узнал цену, лот не трогаю (%s)', name, error)
            time.sleep(2 * REQUEST_PAUSE)
            return None
        time.sleep(REQUEST_PAUSE)
        return price

    def _cancel_lot(self, lot: SellListing) -> bool:
        try:
            self.steam.market.cancel_sell_order(lot.listing_id)
            return True
        except Exception as error:
            self.log.warning('%s: лот не снялся (%s)', lot.market_hash_name, error)
            return False
        finally:
            time.sleep(REQUEST_PAUSE)

    def _sell_inventory(self, on_sale: Counter[str]) -> None:
        prices: dict[str, int] = {}

        for game in GAMES:
            items = self.steam.get_my_inventory(game)
            time.sleep(INVENTORY_PAUSE)

            results = Counter(self._sell_item(item, game, prices, on_sale) for item in items)
            summary = ', '.join(f'{result} {count}' for result, count in results.most_common())
            self.log.info('%s: предметов %d%s', game.title, len(items), f' ({summary})' if summary else '')

    def _sell_item(self, item: InventoryItem, game: Game, prices: dict[str, int], on_sale: Counter[str]) -> str:
        """Выставляет предмет на копейку дешевле маркета и возвращает, чем это кончилось."""
        name = item.market_hash_name
        if not item.marketable:
            return 'нельзя продать'

        if self.ignored_items.get_by_market_hash_name(name) is not None:
            return 'в игноре'

        price = self._get_market_price(item, prices) - 1

        if price <= self.settings.min_price:
            self.ignored_items.create(IgnoredItemCreate(market_hash_name=name))
            if price < 0:
                self.log.warning('%s: в игнор, цену узнать не удалось', name)
            else:
                self.log.info('%s: в игнор, цена %s слишком низкая', name, format_rub(price))
            return 'добавил в игнор'

        if on_sale[name] >= self.settings.max_per_item:
            return 'сверх лимита'

        seller_price = get_seller_price(price, self.wallet)
        on_sale[name] += 1  # до запроса: лот мог появиться, даже если дальше случится ошибка
        try:
            result = self.steam.market.create_sell_order(item.asset_id, game, str(seller_price), item.amount)
            time.sleep(REQUEST_PAUSE)
        except Exception as error:
            self.log.warning('%s: не выставился (%s)', name, error)
            return 'ошибка'

        self._confirm_waiting_lots()

        if not result.get('success'):
            self.log.warning('%s: Steam не принял лот (%s)', name, result.get('message') or result)
            return 'ошибка'

        self.log.info('%s: выставил за %s, получим %s', name, format_rub(price), format_rub(seller_price))
        return 'выставил'

    def _get_market_price(self, item: InventoryItem, prices: dict[str, int]) -> int:
        """Самая низкая цена на маркете. 0 — узнать не удалось."""
        name = item.market_hash_name
        if name in prices:
            return prices[name]
        try:
            prices[name] = self.steam.market.get_lowest_price(item.app_id, item.context_id, name)
            return prices[name]
        except Exception as error:
            self.log.debug('%s: не узнал цену (%s)', name, error)
            return 0
        finally:
            time.sleep(REQUEST_PAUSE)

    def _confirm_waiting_lots(self) -> None:
        try:
            if confirmed := self.steam.confirmations.confirm_market_listings():
                self.log.info('Подтвердил зависшие лоты: %d', confirmed)
        except Exception as error:
            self.log.warning('Не удалось подтвердить зависшие лоты (%s)', error)
