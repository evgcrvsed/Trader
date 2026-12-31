from datetime import UTC, datetime, timedelta

from pydantic import ValidationError

from bots.base import BaseBot
from core.telegram import IMPORTANT
from domain.pricing import get_junk_price, get_seller_price
from domain.sales import summarize
from schemas.settings import ParserSettings
from services.market_item import MarketItemService
from services.price import PriceService
from steam.client import SteamClient
from steam.exceptions import ApiException
from steam.schemas import OrderBook, WalletInfo

MAX_FAILURES = 3  # подряд: значит, дело не в предмете, а в Steam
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
        self._check_all(app_id, [item.name for item in page.items])

        done = start + len(page.items)
        is_finished = not page.items or done >= page.total
        self.items.save_progress(app_id, page, done, is_finished)
        self.log.info('%s: %d из %d', page.game or app_id, done, page.total)
        if is_finished:
            self.log.info('%s: собрал, результат на странице «Парсер»', page.game or app_id, extra=IMPORTANT)

    def _check_all(self, app_id: str, names: list[str]) -> None:
        """Предмет, на котором Steam спотыкается, пропускаем: иначе сбор застрянет на нём навсегда."""
        known = self.items.get_with_sales(app_id, datetime.now(UTC) - SALES_LIFETIME)
        failures = 0
        for name in names:
            if name in known:
                continue
            try:
                self._check(app_id, name)
                failures = 0
            except (ApiException, ValidationError) as error:
                failures += 1
                if failures == MAX_FAILURES:
                    raise ApiException('Steam не отвечает на несколько предметов подряд') from error
                self.log.info('%s: Steam ответил с ошибкой, пропускаю', name)

    def _check(self, app_id: str, name: str) -> None:
        """Узнаёт цену предмета. Продажи спрашивает, только если на нём вообще можно заработать."""
        book = self.prices.get(app_id, name)
        if book and book.has_sellers and self._is_profitable(book):
            history = self.steam.market.get_price_history(app_id, name)
            self.items.save_sales(app_id, name, summarize(history.points, datetime.now(UTC)))

    def _is_profitable(self, book: OrderBook) -> bool:
        return get_seller_price(book.sell_order - 1, self.wallet) > max(book.buy_order + 1, self.wallet.lowest_price)

