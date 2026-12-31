from datetime import UTC, datetime, timedelta

from pydantic import ValidationError

from bots.base import BaseBot
from core.telegram import IMPORTANT
from domain.pricing import get_junk_price, get_seller_price
from domain.sales import summarize
from schemas.market_item import ParsedGameRead
from schemas.settings import ParserSettings
from services.market_item import MarketItemService
from services.price import PriceService
from steam.client import SteamClient
from steam.exceptions import ApiException, TooManyRequests
from steam.models import GameOptions
from steam.schemas import FoundItem, OrderBook, WalletInfo

MAX_FAILURES = 3  # подряд: значит, дело не в предмете, а в Steam
SALES_LIFETIME = timedelta(days=1)  # после перезапуска продажи недавних предметов заново не спрашиваем
# В TF2 сорок тысяч предметов, а перепродажа у владельца окупалась только на скинах оружия
SECTIONS = {GameOptions.TF2.app_id: ('скины оружия', {'Quality': ['paintkitweapon']})}


class ParserBot(BaseBot):
    """Собирает предметы игр с ценами и продажами. Игры берёт по очереди, предметы — от самых ходовых."""

    name = 'Парсер'

    def __init__(
        self, steam: SteamClient, wallet: WalletInfo, prices: PriceService, items: MarketItemService, settings: ParserSettings,
    ) -> None:
        super().__init__(steam)
        self.wallet = wallet
        self.prices = prices
        self.items = items
        self.settings = settings
        self.are_pages_limited = False

    def next_game(self) -> str | None:
        """Первая игра из очереди, которая собрана ещё не вся."""
        return next((app_id for app_id in self.settings.games if not self.items.get_game(app_id).parsed_at), None)

    def process(self) -> None:
        """Одна страница поиска, до 30 предметов: это две-три минуты."""
        app_id = self.next_game()
        if app_id is None:
            return
        section, filters = SECTIONS.get(app_id, ('', {}))
        game = self.items.get_game(app_id)
        page = self.steam.market.search(app_id, game.next_start, self.settings.max_price, filters)
        if page.game:
            game.title = f'{page.game} ({section})' if section else page.game
        game.total = min(page.total, self.settings.max_items)
        self.items.save_found(app_id, page)
        self._check_all(game, page.items[:game.total - game.next_start])

        self.log.info('%s: проверено предметов: %d из %d', game.title or app_id, game.next_start, game.total)
        if not page.items or game.next_start >= game.total:
            game.next_start, game.parsed_at = 0, datetime.now(UTC)
            self.log.info('%s: собрал, результат на странице «Парсер»', game.title or app_id, extra=IMPORTANT)
        self.items.save_game(game)

    def _check_all(self, game: ParsedGameRead, items: list[FoundItem]) -> None:
        """Предмет, на котором Steam спотыкается, пропускаем: иначе сбор застрянет на нём навсегда."""
        junk_price = get_junk_price(self.prices.get_minimum())
        known = self.items.get_with_sales(game.app_id, datetime.now(UTC) - SALES_LIFETIME)
        start, failures = game.next_start, 0
        for number, item in enumerate(items, start + 1):
            price = item.get_price(self.wallet.currency)
            is_junk = price is not None and price <= junk_price
            if not is_junk and item.name not in known:
                try:
                    self._check(game.app_id, item)
                except (ApiException, ValidationError) as error:
                    failures += 1
                    if failures == MAX_FAILURES:
                        raise ApiException('Steam не отвечает на несколько предметов подряд') from error
                    self.log.info('%s: Steam ответил с ошибкой, пропускаю', item.name)
                    continue
            failures = 0
            game.next_start = number
            self.items.save_game(game)  # счётчик в кабинете идёт по предметам
        game.next_start = start + len(items)

    def _check(self, app_id: str, item: FoundItem) -> None:
        """Узнаёт цену предмета и его продажи."""
        if item.group or self.are_pages_limited:
            book = self.prices.get(app_id, item.name)
            if book is None or not self._is_profitable(book):  # на нём не заработать, продажи знать незачем
                return
            history = self.steam.market.get_price_history(app_id, item.name)
        else:
            try:
                book, history = self.steam.market.get_item(app_id, item.name)
            except TooManyRequests:
                self.are_pages_limited = True  # дальше по-старому, двумя запросами
                raise
            self.prices.save(app_id, item.name, book)
        self.items.save_sales(app_id, item.name, summarize(history.points, datetime.now(UTC)))

    def _is_profitable(self, book: OrderBook) -> bool:
        income = get_seller_price(book.sell_order - 1, self.wallet)
        return book.has_sellers and income > max(book.buy_order + 1, self.wallet.lowest_price)
