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
from steam.schemas import OrderBook, SearchPage, WalletInfo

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
        page = self.steam.market.search(app_id, start, self.settings.max_price)
        self.items.save_found(app_id, page)
        worthy = self._check_all(app_id, page, start)

        done = start + len(page.items)
        # Предметы идут от дорогих к дешёвым: если вся страница — мусор, дальше только он
        is_finished = not worthy or done >= page.total
        self.items.save_progress(app_id, page, done, is_finished)
        self.log.info('%s: проверено предметов: %d из %d', page.game or app_id, done, page.total)
        if is_finished:
            self.log.info('%s: собрал, результат на странице «Парсер»', page.game or app_id, extra=IMPORTANT)

    def _check_all(self, app_id: str, page: SearchPage, start: int) -> int:
        """Возвращает, сколько предметов дороже мусора.

        Предмет, на котором Steam спотыкается, пропускаем: иначе сбор застрянет на нём навсегда.
        """
        junk_price = get_junk_price(self.prices.get_minimum())
        known = self.items.get_with_sales(app_id, datetime.now(UTC) - SALES_LIFETIME)
        worthy = failures = 0
        for number, item in enumerate(page.items, start + 1):
            try:
                worthy += item.name in known or self._check(app_id, item.name, junk_price)
            except (ApiException, ValidationError) as error:
                failures += 1
                if failures == MAX_FAILURES:
                    raise ApiException('Steam не отвечает на несколько предметов подряд') from error
                self.log.info('%s: Steam ответил с ошибкой, пропускаю', item.name)
                continue
            failures = 0
            self.items.save_progress(app_id, page, number, is_finished=False)  # счётчик в кабинете идёт по предметам
        return worthy

    def _check(self, app_id: str, name: str, junk_price: int) -> bool:
        """Узнаёт цену предмета. False — это мусор или его никто не продаёт."""
        book = self.prices.get(app_id, name)
        if book is None or not book.has_sellers or book.sell_order <= junk_price:
            return False
        if self._is_profitable(book):  # об остальных продажи знать незачем: на них не заработать
            history = self.steam.market.get_price_history(app_id, name)
            self.items.save_sales(app_id, name, summarize(history.points, datetime.now(UTC)))
        return True

    def _is_profitable(self, book: OrderBook) -> bool:
        return get_seller_price(book.sell_order - 1, self.wallet) > max(book.buy_order + 1, self.wallet.lowest_price)

