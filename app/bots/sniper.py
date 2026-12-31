from collections import Counter

from bots.base import BaseBot
from domain.pricing import calc_kf, format_rub
from domain.rules import get_reject_reason
from schemas.settings import SniperSettings
from schemas.sniper_item import NO_ORDER, ItemStatus, SniperItemRead
from services.sniper_item import SniperItemService
from steam.client import SteamClient
from steam.exceptions import ApiException
from steam.models import Currency, GameOptions
from steam.schemas import BuyOrder, OrderBook, WalletInfo

CHECKS_PER_PASS = 60
ORDER_RECHECK_MINUTES = 60

OK = 1
NEEDS_CONFIRMATION = 22
LIMIT_EXCEEDED = 25
ALREADY_ORDERED = (29, 30)


class OrderLimitReached(Exception):
    """Steam больше не принимает заявки: их сумма упёрлась в лимит кошелька."""


class SniperBot(BaseBot):
    """Держит заявки на покупку предметов с большим спредом, на копейку выше лучшей чужой."""

    name = 'Снайпер'

    def __init__(self, steam: SteamClient, wallet: WalletInfo, items: SniperItemService, settings: SniperSettings) -> None:
        super().__init__(steam)
        self.wallet = wallet
        self.items = items
        self.settings = settings

    def process(self) -> None:
        orders = {order.order_id: order for order in self.steam.market.get_my_orders()}
        self._sync_orders(orders)
        self.orders_count = len(orders)
        self.owned = self._load_owned()

        placed = self.items.get_orders_to_check(CHECKS_PER_PASS, ORDER_RECHECK_MINUTES)
        candidates = self.items.get_candidates(CHECKS_PER_PASS - len(placed))
        self.log.info('Заявок %d, проверяю из них %d и новых предметов %d', len(orders), len(placed), len(candidates))

        results: Counter[str] = Counter()
        try:
            for item in placed:
                results[self._check_order(item)] += 1
            for item in candidates:
                results[self._check_candidate(item)] += 1
        except OrderLimitReached as error:
            self.log.warning('%s', error)
        self.log.info('Проход закончен: %s', ', '.join(f'{name} {count}' for name, count in results.most_common()) or 'проверять нечего')

    def _sync_orders(self, orders: dict[str, BuyOrder]) -> None:
        """Сверяет базу со Steam: заявки могли исполниться или появиться без нас."""
        by_item = {(order.app_id, order.name): order for order in orders.values()}
        gone = 0
        for item in self.items.get_with_orders():
            if item.buy_order_id not in orders and (item.game_id, item.name) not in by_item:
                self._forget_order(item)
                gone += 1
        for item in self.items.get_by_names(list(by_item)):
            order = by_item[item.game_id, item.name]
            if item.buy_order_id != order.order_id:
                self._remember_order(item, order.order_id, order.price)
        if gone:
            self.log.info('Исполнилось или исчезло заявок: %d', gone)

    def _load_owned(self) -> set[tuple[str, str]]:
        """Что уже есть в инвентаре и на продаже: второй раз не покупаем."""
        owned = {(lot.app_id, lot.name) for lot in self.steam.market.get_my_lots()}
        for game_id in self.items.get_game_ids():
            owned |= {(item.app_id, item.name) for item in self.steam.get_my_inventory(GameOptions.by_app_id(game_id))}
        return owned

    def _check_order(self, item: SniperItemRead) -> str:
        """Проверяет выставленную заявку: ещё выгодна? не перебили?"""
        book = self._load_book(item)
        if book is None:
            return 'без цены'

        if reason := self._why_reject(item, book):
            self.steam.market.cancel_order(item.buy_order_id)
            self._forget_order(item)
            self.orders_count -= 1
            self.log.info('%s: снял заявку, %s', item.name, reason)
            return 'снял'

        if item.buy_order >= book.buy_order:
            return 'первая'

        # Новую ставим только после того, как Steam подтвердил снятие старой. Иначе купим дважды
        self.steam.market.cancel_order(item.buy_order_id)
        old_price = item.buy_order
        self._forget_order(item)
        self.orders_count -= 1
        if not self._place_order(item, book.buy_order + 1):
            return 'ошибка'
        self.log.info('%s: перебили, поднял %s -> %s', item.name, format_rub(old_price), format_rub(item.buy_order))
        return 'поднял'

    def _check_candidate(self, item: SniperItemRead) -> str:
        if (item.game_id, item.name) in self.owned:
            self.items.touch(item)
            return 'уже есть'

        book = self._load_book(item)
        if book is None:
            return 'без цены'
        if self._why_reject(item, book):
            return 'не подходит'
        if self.orders_count >= self.settings.max_buy_orders:
            return 'сверх лимита'
        if not self._place_order(item, book.buy_order + 1):
            return 'ошибка'
        self.log.info(
            '%s: заявка %s, продают от %s, спред %g%%',
            item.name, format_rub(item.buy_order), format_rub(book.sell_order), item.kf,
        )
        return 'выставил'

    def _load_book(self, item: SniperItemRead) -> OrderBook | None:
        """Загружает стакан и запоминает цены. None — Steam предмет не знает или никто не продаёт."""
        book = self.steam.market.get_order_book(item.game_id, item.name)
        if book and book.currency != Currency.RUB:
            raise ApiException(f'Steam отдал цены в валюте {book.currency}, а не в рублях')

        has_price = book is not None and book.has_sellers
        item.market_buy = book.buy_order if book else None
        item.market_sell = book.sell_order if has_price else None
        item.kf = calc_kf(book.buy_order, book.sell_order) if has_price else None
        self.items.touch(item)
        return book if has_price else None

    def _why_reject(self, item: SniperItemRead, book: OrderBook) -> str | None:
        price = book.buy_order + 1
        if price > self.wallet.balance:
            return f'{format_rub(price)} больше баланса'
        if price < self.wallet.lowest_price:
            return f'{format_rub(price)} меньше минимума маркета'
        return get_reject_reason(book, item.kf, self.settings)

    def _place_order(self, item: SniperItemRead, price: int) -> bool:
        create = self.steam.market.create_order
        result = create(item.game_id, item.name, price, Currency.RUB)
        if result.code == NEEDS_CONFIRMATION and result.confirmation_id:
            self.steam.confirmations.confirm_buy_order(result.confirmation_id)
            result = create(item.game_id, item.name, price, Currency.RUB, result.confirmation_id)

        if result.code == LIMIT_EXCEEDED:
            raise OrderLimitReached('Steam больше не принимает заявки: их сумма упёрлась в лимит кошелька')
        if result.code != OK or not result.order_id:
            reason = 'заявка уже есть' if result.code in ALREADY_ORDERED else f'код {result.code}'
            self.log.warning('%s: Steam не принял заявку, %s', item.name, reason)
            return False

        self._remember_order(item, result.order_id, price)
        self.orders_count += 1
        return True

    def _remember_order(self, item: SniperItemRead, order_id: str, price: int) -> None:
        item.status = ItemStatus.LISTING
        item.buy_order_id = order_id
        item.buy_order = price
        self.items.save(item)

    def _forget_order(self, item: SniperItemRead) -> None:
        item.status = ItemStatus.IDLE
        item.buy_order_id = NO_ORDER
        self.items.save(item)
