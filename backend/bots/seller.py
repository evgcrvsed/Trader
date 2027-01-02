from collections import defaultdict
from collections.abc import Iterable
from datetime import timedelta

from requests.exceptions import RequestException

from bots.base import STEAM_ERRORS, BaseBot, Patience
from core.language import tr
from core.telegram import IMPORTANT
from domain.pricing import format_rub, get_buyer_price, get_junk_price, get_seller_price
from schemas.market_item import ItemKey
from schemas.settings import SellerSettings
from services.ignored_item import IgnoredItemService
from services.inventory import InventoryService
from services.lot import LotService
from services.order import OrderService
from services.price import PriceService
from steam.client import SteamClient
from steam.exceptions import ApiException, ConfirmationExpected, InvalidCredentials, TooManyRequests
from steam.models import GameOptions
from steam.schemas import NO_SELLERS, InventoryItem, Lot, WalletInfo

FRESH = timedelta(minutes=5)  # по цене старше этого не выставляем
PROGRESS_STEP = 20


class SellerBot(BaseBot):
    """Выставляет предметы из инвентаря на копейку дешевле самого дешёвого чужого лота."""

    name = 'Продавец'

    def __init__(
        self,
        account_id: int,
        steam: SteamClient,
        wallet: WalletInfo,
        inventories: InventoryService,
        prices: PriceService,
        ignored_items: IgnoredItemService,
        lots: LotService,
        orders: OrderService,
        settings: SellerSettings,
    ) -> None:
        super().__init__(steam)
        self.account_id = account_id
        self.wallet = wallet
        self.inventories = inventories
        self.prices = prices
        self.ignored_items = ignored_items
        self.lots = lots
        self.orders = orders
        self.settings = settings
        self.unconfirmed: set[str] = set()
        self.refused: set[str] = set()  # эти экземпляры Steam не принял, поэтому сначала предлагаем другие такие же
        self.review_patience = Patience(self.log)  # отдельно: удачная проверка лота не прощает сбоев при продаже
        self.market_minimum = 0
        self.bought: set[ItemKey] = set()  # купленное по заявкам продаём, даже если игру для продажи не выбрали

    @property
    def min_price(self) -> int:
        """До этой цены предмет — мусор, его никто не купит."""
        return max(self.settings.min_price or 0, get_junk_price(max(self.market_minimum, self.wallet.lowest_price)))

    def process(self) -> None:
        self.market_minimum = self.prices.get_minimum()
        self.bought = self.orders.get_unsold()
        on_sale = self._review_lots()
        found = self._find_items(on_sale)
        self.log.info('К продаже разных предметов: %d', len(found))

        listed = 0
        for number, (key, items) in enumerate(found.items(), start=1):
            self.show('Выбираю цену', item=key, look=items[0].look, number=number, total=len(found))
            with self.patience.attempt(key.name):
                if price := self._choose_price(items[0], on_sale.get(key, [])):
                    listed += self._sell(items, price)
            if number % PROGRESS_STEP == 0:
                self.log.info('Проверил %d из %d, выставил %d', number, len(found), listed)
        self._confirm()
        if self.unconfirmed:
            self.log.warning('Ждут подтверждения в Steam Guard: %d, повторю в начале следующего круга', len(self.unconfirmed))
        self.log.info('Готово, выставил %d', listed)

    def _is_for_sale(self, key: ItemKey) -> bool:
        return key.app_id in self.settings.games or key in self.bought

    def _refresh_wallet(self) -> None:
        wallet = self.steam.get_wallet_info()
        if wallet is None:
            raise InvalidCredentials('Вход больше не действует')
        if wallet.lowest_price != self.wallet.lowest_price:
            now, before = format_rub(wallet.lowest_price), format_rub(self.wallet.lowest_price)
            self.log.info('Минимум маркета теперь %s, был %s', now, before, extra=IMPORTANT)
        self.wallet = wallet

    def _review_lots(self) -> dict[ItemKey, list[Lot]]:
        """Снимает лоты, которые перебили по цене, и возвращает остальные."""
        self.show('Смотрю, что стоит на продаже')
        my_lots = self.steam.market.get_my_lots()
        self.lots.replace_all(self.account_id, my_lots)
        self.log.info('Лотов на маркете: %d', len(my_lots))
        # Подтверждаем до проверки цен: она долгая и может прерваться. Лоты других игр — дело владельца
        self.unconfirmed = {lot.listing_id for lot in my_lots if lot.is_waiting and self._is_for_sale(ItemKey(lot.app_id, lot.name))}
        self._confirm()

        if any(lot.price != get_buyer_price(lot.seller_price, self.wallet) for lot in my_lots):
            self._refresh_wallet()  # Steam меняет комиссии вслед за курсом, без этого промахнёмся мимо первого места
        lots = group(my_lots)
        for number, (key, group_lots) in enumerate(lots.items(), start=1):
            if not self._is_for_sale(key):
                continue
            self.show('Проверяю, не перебили ли цену', item=key, look=group_lots[0].look, number=number, total=len(lots))
            with self.review_patience.attempt(key.name):
                if reason := self._why_remove(key, group_lots):
                    self.log.info('%s: снимаю %s', key.name, reason)
                    lots[key] = [lot for lot in group_lots if not self._cancel(lot)]
        return lots

    def _why_remove(self, key: ItemKey, lots: list[Lot]) -> str | None:
        my_price = min(lot.price for lot in lots)
        if my_price <= self.min_price:
            return tr('лот %s, это почти минимум маркета', format_rub(my_price))
        lot = lots[0]
        if lot.market_low and lot.market_low_currency == self.wallet.currency and lot.market_low >= my_price:
            return None

        book = self.prices.load(*key)
        if book and book.sell_order < my_price:
            return tr('лот %s, на маркете уже %s', format_rub(my_price), format_rub(book.sell_order))
        return None

    def _cancel(self, lot: Lot) -> bool:
        self.show('Снимаю лот за %s', format_rub(lot.price), item=ItemKey(lot.app_id, lot.name), look=lot.look)
        try:
            self.steam.market.cancel_lot(lot.listing_id)
        except ApiException as error:  # например, его только что купили
            self.log.info('%s: лот не снялся. %s', lot.name, error)
            return False
        finally:
            self.inventories.forget(lot.app_id)  # ответ мог потеряться, а лот — сняться
        self.lots.remove(lot.listing_id)
        self.unconfirmed.discard(lot.listing_id)
        return True

    def _find_items(self, on_sale: dict[ItemKey, list[Lot]]) -> dict[ItemKey, list[InventoryItem]]:
        """Предметы, которые пора выставить: не больше лимита одинаковых вместе с уже выставленными."""
        ignored = self.ignored_items.get_active_keys()
        found: dict[ItemKey, list[InventoryItem]] = {}
        games = [*map(GameOptions.by_app_id, self.settings.games), *self.orders.get_ripe_games(self.settings.games)]
        for number, game in enumerate(games, start=1):
            self.show('Ищу в инвентаре, что продать: %s', game.title, number=number, total=len(games))
            try:
                inventory = self.inventories.get(game)
            except TooManyRequests:
                self.log.info('Steam просит не частить с инвентарями, остальные возьму в следующий раз')
                break
            except STEAM_ERRORS:
                self.log.info('%s: Steam не отдал инвентарь, вернусь к нему в следующий раз', game.title)
                continue

            sellable = group(
                item for item in inventory
                if item.can_be_sold and (item.app_id, item.name) not in ignored and self._is_for_sale(ItemKey(item.app_id, item.name))
            )
            count = 0
            for key, items in sellable.items():
                free = self.settings.max_per_item - len(on_sale.get(key, []))
                if free > 0:
                    found[key] = sorted(items, key=lambda item: item.asset_id in self.refused)[:free]
                    count += len(found[key])
            self.log.info('%s: предметов %d, выставить можно %d', game.title, len(inventory), count)
        return found

    def _choose_price(self, item: InventoryItem, my_lots: list[Lot]) -> int | None:
        """Сколько должен заплатить покупатель. None — выставлять не стоит."""
        book = self.prices.get(item.app_id, item.name)
        if book and book.has_sellers and book.sell_order > self.min_price:  # не мусор: для продажи нужна свежая цена
            if my_lots:
                book = self.prices.load(item.app_id, item.name)
            else:
                book = self.prices.get(item.app_id, item.name, lifetime=FRESH)
        highest = self.orders.get_highest_price(item.app_id, item.name, is_alone=book is None or not book.has_sellers)
        if book is None or not (book.has_sellers or highest):
            self.log.info('%s: никто не продаёт, цену взять неоткуда, пропускаю', item.name)
            return None

        price = book.sell_order - 1
        my_prices = [lot.price for lot in my_lots]
        if my_prices and min(my_prices) <= book.sell_order:  # самый дешёвый лот — наш: себя не перебиваем
            foreign = book.get_cheapest_foreign(my_prices)
            price = min(my_prices) if foreign == NO_SELLERS else foreign - 1
        if highest:
            price = max(min(price, highest), book.buy_order)  # если в заявке дают больше, продаём сразу по ней
        price = get_buyer_price(get_seller_price(price, self.wallet), self.wallet)  # такой она выйдет после округления комиссий
        if price <= self.min_price:
            self.ignored_items.ignore(item, book.sell_order, self.settings.ignore_days)
            self.log.info('%s: стоит %s, это почти минимум, пока не продаю', item.name, format_rub(book.sell_order))
            return None
        return price

    def _sell(self, items: list[InventoryItem], price: int) -> int:
        """Выставляет одинаковые предметы и возвращает, сколько лотов Steam принял."""
        seller_price = get_seller_price(price, self.wallet)
        listed = 0
        for item in items:
            self.show('Выставляю за %s', format_rub(price), item=ItemKey(item.app_id, item.name), look=item.look)
            result = self.steam.market.sell(item, seller_price)
            if not result.success:
                self.log.info('%s: Steam не принял лот. %s', item.name, result.message or 'Причину не назвал')
                self.refused.add(item.asset_id)
                break
            listed += 1
            self.inventories.remove(item)
            if result.listing_id:
                self.lots.add(self.account_id, result.listing_id, item, price, seller_price, result.needs_confirmation)
                if result.needs_confirmation:
                    self.unconfirmed.add(result.listing_id)
        if listed:
            self._confirm()
            self.log.info('%s: выставил %d по %s, получим %s', items[0].name, listed, format_rub(price), format_rub(seller_price))
        return listed

    def _confirm(self) -> None:
        """Без подтверждения лот никто не увидит, поэтому подтверждаем сразу. Что не вышло, повторим после следующего лота."""
        if not self.unconfirmed:
            return
        self.show('Подтверждаю лоты в Steam Guard')
        try:
            confirmed = self.steam.confirmations.confirm_lots(self.unconfirmed)
        except (ConfirmationExpected, RequestException):
            return
        self.unconfirmed -= confirmed
        self.lots.set_confirmed(confirmed)


def group[T: (InventoryItem, Lot)](things: Iterable[T]) -> dict[ItemKey, list[T]]:
    groups: dict[ItemKey, list[T]] = defaultdict(list)
    for thing in things:
        groups[ItemKey(thing.app_id, thing.name)].append(thing)
    return dict(groups)
