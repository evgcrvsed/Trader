from bisect import bisect_left
from datetime import UTC, datetime, timedelta
from functools import cache

from bots.base import BaseBot
from core.telegram import IMPORTANT
from domain.pricing import get_junk_price
from schemas.market_item import ParsedGameRead
from schemas.settings import ParserSettings
from services.market_item import MarketItemService
from services.price import PriceService
from steam.client import SteamClient
from steam.exceptions import TooManyRequests
from steam.market import MANY_LOTS_FIRST
from steam.models import GameOptions
from steam.schemas import FoundItem, SearchPage, Variant, WalletInfo

SALES_LIFETIME = timedelta(days=1)  # после перезапуска продажи недавних предметов заново не спрашиваем
SEARCH_PAGE = 30
# Проверено на TF2 и Don't Starve Together: где лотов больше, цены покупки и продажи уже сошлись, где меньше — почти не покупают
MAX_LOTS = 50
MIN_LOTS = 5
VARIANTS = 10  # в CS у скина в одной строке лоты всех степеней износа, StatTrak и сувениров
# В TF2 сорок тысяч предметов, а перепродажа у владельца окупалась только на скинах оружия
SECTIONS = {GameOptions.TF2.app_id: ('скины оружия', {'Quality': ['paintkitweapon']})}


class ParserBot(BaseBot):
    """Собирает предметы игр, на которых можно заработать: цены и продажи. Сначала пробует каждую игру понемногу."""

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
        self.stuck_game: str | None = None

    def next_game(self) -> ParsedGameRead | None:
        """Игра, которая собрана ещё не вся. Когда попробовали все, первой идёт та, где выгодное попадается чаще."""
        games = [self.items.get_game(app_id) for app_id in self.settings.games]
        return min((game for game in games if not game.parsed_at), key=self._get_place, default=None)

    def _get_place(self, game: ParsedGameRead) -> tuple[bool, bool, float]:
        """Место в очереди. Игра, на которой споткнулись, пропускает остальных вперёд."""
        is_tried = game.next_start >= self.settings.portion
        success = self.items.count_profitable(game.app_id) / game.next_start if is_tried else 0
        return game.app_id == self.stuck_game, is_tried, -success

    def has_work(self) -> bool:
        return self.next_game() is not None

    def process(self) -> None:
        """Одна страница поиска, до 30 предметов: это две-три минуты."""
        game = self.next_game()
        if game is None:
            return
        self.stuck_game = game.app_id  # если проход сорвётся, так и останется
        if not game.next_start:
            self._find_borders(game)
        page = self._search(game.app_id, game.first + game.next_start)
        if page.game:
            section, _ = SECTIONS.get(game.app_id, ('', {}))
            game.title = f'{page.game} ({section})' if section else page.game
        self.items.save_found(game.app_id, page.items)
        is_changed = self._check_all(game, page.items[:game.total - game.next_start])

        title = game.title or game.app_id
        if is_changed:  # страницы, где проверять нечего, пролетают за секунды, о них не пишем
            self.log.info('%s: проверено предметов: %d из %d', title, game.next_start, game.total)
        if not page.items or game.next_start >= game.total:
            game.next_start, game.parsed_at = 0, datetime.now(UTC)
            self.log.info('%s: собрал, результат на странице «Парсер»', title, extra=IMPORTANT)
        self.items.save_game(game)
        self.stuck_game = None

    def _search(self, app_id: str, start: int) -> SearchPage:
        _, filters = SECTIONS.get(app_id, ('', {}))
        return self.steam.market.search(app_id, start, filters, MANY_LOTS_FIRST, self.settings.max_price)

    def _find_borders(self, game: ParsedGameRead) -> None:
        """Поиск идёт от самых частых предметов к редким. Где начинается и кончается нужная середина, ищем делением пополам."""
        @cache
        def count_lots(start: int) -> int:
            items = self._search(game.app_id, start).items
            return items[0].lots if items else 0

        most = MAX_LOTS * VARIANTS if game.app_id == GameOptions.CS.app_id else MAX_LOTS
        total = self._search(game.app_id, 0).total
        pages = range(0, total, SEARCH_PAGE)
        first = bisect_left(pages, True, key=lambda start: count_lots(start) <= most)
        last = bisect_left(pages, True, key=lambda start: count_lots(start) < MIN_LOTS)
        game.first = max(0, first - 1) * SEARCH_PAGE  # нужные предметы бывают уже в конце предыдущей страницы
        game.total = min(total, last * SEARCH_PAGE) - game.first

    def _check_all(self, game: ParsedGameRead, items: list[FoundItem]) -> bool:
        """Проверяет предметы и возвращает, было ли среди них что проверять."""
        cheap = max(self.settings.min_price, get_junk_price(self.prices.get_minimum()))
        known = self.items.get_with_sales(game.app_id, datetime.now(UTC) - SALES_LIFETIME)
        start, is_changed = game.next_start, False
        for number, item in enumerate(items, start + 1):
            if item.name in known or not self._is_interesting(item, cheap):
                continue
            is_changed = True
            with self.patience.attempt(item.name):
                self._check(game.app_id, item)
                game.next_start = number
                self.items.save_game(game)  # счётчик в кабинете идёт по предметам
        game.next_start = start + len(items)
        return is_changed

    def _is_interesting(self, item: FoundItem, cheap: int) -> bool:
        if item.has_wear:  # цена в строке — у самой дешёвой степени износа, остальные могут стоить намного больше
            return MIN_LOTS <= item.lots <= MAX_LOTS * VARIANTS
        price = item.get_price(self.wallet.currency)
        return MIN_LOTS <= item.lots <= MAX_LOTS and (price is None or price > cheap)

    def _check(self, app_id: str, item: FoundItem) -> None:
        """Узнаёт продажи предмета и его цену, если на нём вообще можно заработать."""
        variants = self._load_variants(app_id, item)
        self.items.save_found(app_id, variants)
        for variant in variants:
            book = variant.book
            if book:
                self.prices.save(app_id, variant.name, book)
            elif self.items.can_pay_off(app_id, variant.history):
                book = self.prices.get(app_id, variant.name)
            self.items.save_history(app_id, variant.name, variant.history, book)

    def _load_variants(self, app_id: str, item: FoundItem) -> list[Variant]:
        if self.are_pages_limited:
            history = self.steam.market.get_price_history(app_id, item.name)
            return [Variant(name=item.name, look=item.look, history=history)]
        try:
            return self.steam.market.get_variants(app_id, item.group or item.name)
        except TooManyRequests:
            self.are_pages_limited = True  # дальше без страниц: сначала продажи, потом цена
            raise
