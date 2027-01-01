from datetime import UTC, datetime, timedelta

from bots.base import BaseBot
from core.telegram import IMPORTANT
from domain.demand import Demand, get_demand_by_sales
from domain.flips import can_pay_off
from domain.pricing import get_junk_price
from schemas.market_item import ParsedGameRead
from schemas.settings import ParserSettings
from services.market_item import MarketItemService
from services.price import PriceService
from steam.client import SteamClient
from steam.exceptions import TooManyRequests
from steam.market import POPULAR_FIRST
from steam.models import GameOptions
from steam.schemas import FoundItem, Variant, WalletInfo

SALES_LIFETIME = timedelta(days=1)  # после перезапуска продажи недавних предметов заново не спрашиваем
MIN_SAMPLE = 10  # по стольким предметам уже видно, что дальше никого не покупают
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
        self.stuck_game: str | None = None

    def next_game(self) -> str | None:
        """Первая игра из очереди, которая собрана ещё не вся. Та, на которой споткнулись, пропускает остальных вперёд."""
        waiting = [app_id for app_id in self.settings.games if not self.items.get_game(app_id).parsed_at]
        return min(waiting, key=lambda app_id: app_id == self.stuck_game, default=None)

    def has_work(self) -> bool:
        return self.next_game() is not None

    def process(self) -> None:
        """Одна страница поиска, до 30 предметов: это две-три минуты."""
        app_id = self.next_game()
        if app_id is None:
            return
        self.stuck_game = app_id  # если проход сорвётся, так и останется
        section, filters = SECTIONS.get(app_id, ('', {}))
        game = self.items.get_game(app_id)
        page = self.steam.market.search(app_id, game.next_start, filters, POPULAR_FIRST, self.settings.max_price)
        if page.game:
            game.title = f'{page.game} ({section})' if section else page.game
        game.total = min(page.total, self.settings.max_items)
        self.items.save_found(app_id, page.items)
        self._check_all(game, page.items[:game.total - game.next_start])

        self.log.info('%s: проверено предметов: %d из %d', game.title or app_id, game.next_start, game.total)
        if not page.items or game.next_start >= game.total or self._is_tail(app_id, page.items):
            game.next_start, game.parsed_at = 0, datetime.now(UTC)
            self.log.info('%s: собрал, результат на странице «Парсер»', game.title or app_id, extra=IMPORTANT)
        self.items.save_game(game)
        self.stuck_game = None

    def _check_all(self, game: ParsedGameRead, items: list[FoundItem]) -> None:
        junk_price = get_junk_price(self.prices.get_minimum())
        known = self.items.get_with_sales(game.app_id, datetime.now(UTC) - SALES_LIFETIME)
        start = game.next_start
        for number, item in enumerate(items, start + 1):
            price = item.get_price(self.wallet.currency)
            is_junk = price is not None and price <= junk_price and not item.has_wear
            if item.name in known or is_junk:
                continue
            with self.patience.attempt(item.name):
                self._check(game.app_id, item)
                game.next_start = number
                self.items.save_game(game)  # счётчик в кабинете идёт по предметам
        game.next_start = start + len(items)

    def _check(self, app_id: str, item: FoundItem) -> None:
        """Узнаёт продажи предмета и его цену, если на нём вообще можно заработать."""
        variants = self._load_variants(app_id, item)
        self.items.save_found(app_id, variants)
        for variant in variants:
            sales = self.items.save_history(app_id, variant.name, variant.history)
            if variant.book:
                self.prices.save(app_id, variant.name, variant.book)
            elif can_pay_off(sales, self.wallet):
                self.prices.get(app_id, variant.name)

    def _load_variants(self, app_id: str, item: FoundItem) -> list[Variant]:
        if self.are_pages_limited:
            history = self.steam.market.get_price_history(app_id, item.name)
            return [Variant(name=item.name, look=item.look, history=history)]
        try:
            return self.steam.market.get_variants(app_id, item.group or item.name)
        except TooManyRequests:
            self.are_pages_limited = True  # дальше без страниц: сначала продажи, потом цена
            raise

    def _is_tail(self, app_id: str, items: list[FoundItem]) -> bool:
        """Предметы идут от самых ходовых. Если целую страницу почти не покупают, дальше будет только хуже."""
        sold = self.items.get_sold(app_id, [item.name for item in items])
        return len(sold) >= MIN_SAMPLE and all(get_demand_by_sales(count or 0) == Demand.COLD for count in sold)
