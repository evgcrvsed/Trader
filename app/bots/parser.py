from datetime import UTC, datetime, timedelta

from bots.base import BaseBot
from core.telegram import IMPORTANT
from domain.pricing import get_junk_price, get_seller_price
from schemas.settings import ParserSettings
from services.market_item import MarketItemService
from services.price import PriceService
from steam.client import SteamClient
from steam.schemas import OrderBook, PriceHistory, WalletInfo

SALES_PERIOD = timedelta(days=30)
SALES_LIFETIME = timedelta(days=1)  # после перезапуска продажи недавних предметов заново не спрашиваем


class ParserBot(BaseBot):
    """Собирает предметы игр с ценами и продажами за месяц. Игры берёт по очереди, предметы — от дорогих к дешёвым."""

    name = 'Парсер'

    def __init__(
        self, steam: SteamClient, wallet: WalletInfo, prices: PriceService, items: MarketItemService, settings: ParserSettings,
    ) -> None:
        super().__init__(steam)
        self.wallet = wallet
        self.prices = prices
        self.items = items
        self.settings = settings

    def next_game(self) -> str | None:
        """Первая игра из очереди, которая собрана ещё не вся."""
        return next((app_id for app_id in self.settings.games if not self.items.get_game(app_id).parsed_at), None)

    def process(self) -> None:
        """Одна страница поиска, до 30 предметов: это минуты три-пять."""
        app_id = self.next_game()
        if app_id is None:
            return
        start = self.items.get_game(app_id).next_start
        junk_price = get_junk_price(self.prices.get_minimum())
        page = self.steam.market.search(app_id, start, junk_price + 1, self.settings.max_price)
        self.items.save_found(app_id, page)
        known = self.items.get_with_sales(app_id, datetime.now(UTC) - SALES_LIFETIME)
        for item in page.items:
            if item.name not in known:
                self._check(app_id, item.name)

        done = start + len(page.items)
        is_finished = not page.items or done >= page.total
        self.items.save_progress(app_id, page, done, is_finished)
        self.log.info('%s: %d из %d', page.game or app_id, done, page.total)
        if is_finished:
            self.log.info('%s: собрал, результат на странице «Парсер»', page.game or app_id, extra=IMPORTANT)

    def _check(self, app_id: str, name: str) -> None:
        """Узнаёт цену предмета. Продажи спрашивает, только если на нём вообще можно заработать."""
        book = self.prices.get(app_id, name)
        if book and book.has_sellers and self._is_profitable(book):
            sold, usual_price = count_sales(self.steam.market.get_price_history(app_id, name))
            self.items.save_sales(app_id, name, sold, usual_price)

    def _is_profitable(self, book: OrderBook) -> bool:
        return get_seller_price(book.sell_order - 1, self.wallet) > max(book.buy_order + 1, self.wallet.lowest_price)


def count_sales(history: PriceHistory) -> tuple[int, int | None]:
    """Сколько раз предмет купили за месяц и какая цена стоит посередине этих покупок."""
    since = datetime.now(UTC) - SALES_PERIOD
    recent = sorted((point.price, point.count) for point in history.points if point.time >= since)
    sold = sum(count for _, count in recent)
    passed = 0
    for price, count in recent:
        passed += count
        if passed * 2 >= sold:
            return sold, price
    return 0, None
