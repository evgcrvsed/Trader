from bisect import bisect_left
from datetime import UTC, datetime, timedelta
from functools import cache, partial
from typing import Any

from bots.base import BaseBot
from core.language import tr
from domain.flips import is_gap_wide
from domain.pricing import get_junk_price
from schemas.market_item import ItemKey, MarketGameRead, ParsedGameRead
from schemas.settings import ParserSettings
from services.market_item import MarketItemService
from services.price import PriceService
from steam.client import SteamClient
from steam.exceptions import TooManyRequests
from steam.market import MANY_LOTS_FIRST, SteamMarket
from steam.models import Currency, GameOptions
from steam.readers import AccountReader, Desk, Errand, GuestPool, Reader, unwrap
from steam.schemas import FoundItem, OrderBook, SearchPage, Variant

SALES_LIFETIME = timedelta(days=1)  # после перезапуска продажи недавних предметов заново не спрашиваем
SEARCH_PAGE = 30
# Проверено на TF2 и Don't Starve Together: где лотов больше, цены покупки и продажи уже сошлись, где меньше — почти не покупают
LOTS = range(5, 51)
WIDE_LOTS = range(2, 1001)  # но через прокси проверить предмет почти ничего не стоит, и смотрим почти всё
VARIANTS = 10  # в CS у скина в одной строке лоты всех степеней износа, StatTrak и сувениров
SMALL_GAME = 1800  # предметов: такую быстрее прочитать целиком, чем искать, где в ней середина
GAMES_LIFETIME = timedelta(days=7)
NOTES = {GameOptions.STEAM.app_id: 'карточки, фоны, смайлики'}


def get_note(app_id: str) -> str:
    """Что это за предметы, если по названию игры не понять."""
    return tr(NOTES.get(app_id, ''))


class ParserBot(BaseBot):
    """Собирает предметы игр, на которых можно заработать: цены и продажи. Сначала пробует каждую игру понемногу."""

    name = 'Парсер'
    desk = Desk.PAGES  # без чего ему не работать

    def __init__(self, steam: SteamClient, reader: Reader, items: MarketItemService, settings: ParserSettings) -> None:
        super().__init__(steam)
        self.reader = reader
        self.items = items
        self.settings = settings
        self.lots = WIDE_LOTS if isinstance(reader, GuestPool) else LOTS
        self.are_pages_limited = False
        self.stuck_game: str | None = None

    def next_game(self) -> ParsedGameRead | None:
        return self.items.get_next_game(self.items.get_games_to_scan(self.settings), self.settings.portion, self.stuck_game)

    def has_work(self) -> bool:
        return self.next_game() is not None or self._are_games_old()

    def _are_games_old(self) -> bool:
        return self.items.are_market_games_old(datetime.now(UTC) - GAMES_LIFETIME)

    def process(self) -> None:
        """Страница поиска, до 30 предметов, а через прокси сразу много страниц. Это несколько минут."""
        if self._are_games_old():
            return self._load_games()
        game = self.next_game()
        if game is None:
            return
        self.stuck_game = game.app_id  # если проход сорвётся, так и останется
        self.show('Листаю предметы: %s', self._get_title(game), number=game.next_start, total=game.total)
        if not game.next_start:
            self._find_borders(game)
        end = min(game.total, game.next_start + SEARCH_PAGE * self.reader.pages)
        items = self._load_items(game, end)
        self.items.save_found(game.app_id, items)
        is_changed = self._check_all(game, items)

        title = self._get_title(game)
        if is_changed:  # страницы, где проверять нечего, пролетают за секунды, о них не пишем
            self.log.info('%s: проверено предметов: %d из %d', title, game.next_start, game.total)
        if not items or game.next_start >= game.total:
            game.next_start, game.parsed_at = 0, datetime.now(UTC)
            if good := self.items.count_good().get(game.app_id):
                self.log.info('%s: собрал, выгодных предметов %d', title, good)
            else:
                self.log.info('%s: собрал, ничего стоящего, убрал в архив', title)
        self.items.save_game(game)
        self.stuck_game = None
        if game.parsed_at and self.next_game() is None:
            self.log.info('Собрал все игры, через день начну обновлять цены')

    @staticmethod
    def _get_title(game: ParsedGameRead) -> str:
        """Как назвать игру владельцу: если собираем не всю, говорим, какую часть."""
        known = {option.app_id: option.title for option in GameOptions.all()}  # владелец мог вписать и другую игру
        title, note = game.title or known.get(game.app_id, game.app_id), get_note(game.app_id)
        return f'{title} ({note})' if note else title

    def _search(self, reader: Any, app_id: str, start: int) -> SearchPage:
        return reader.market.search(app_id, start, {}, MANY_LOTS_FIRST, self.settings.max_price)

    def _load_games(self) -> None:
        """Какие игры вообще есть на маркете и сколько в них предметов: из них владелец выбирает, что собирать."""
        self.show('Узнаю, какие игры есть на маркете')
        titles = self.reader.ask(lambda reader: reader.market.get_games())
        sizes: dict[str, int] = {}
        if not isinstance(self.reader, AccountReader):  # это по запросу на игру, аккаунту такое долго
            answers = self.reader.read(lambda reader, app_id: reader.market.search(app_id, 0, {}, MANY_LOTS_FIRST), titles)
            for app_id, answer in answers:
                if not isinstance(answer, Exception):
                    sizes[app_id] = answer.total
        self.items.save_market_games(MarketGameRead(app_id=app_id, title=title, items=sizes.get(app_id)) for app_id, title in titles.items())
        self.log.info('На маркете есть предметы %d игр, выбрать нужные можно в настройках парсера', len(titles))

    def _load_items(self, game: ParsedGameRead, end: int) -> list[FoundItem]:
        """Предметы от того места, где остановились, и до end."""
        starts = range(game.next_start, end, SEARCH_PAGE)
        answers = self.reader.read(lambda reader, start: self._search(reader, game.app_id, game.first + start), starts)
        pages = {start: unwrap(page) for start, page in answers}
        items = [item for start in starts for item in pages[start].items]
        game.title = next((page.game for page in pages.values() if page.game), game.title)
        return items[:end - game.next_start]

    def _find_borders(self, game: ParsedGameRead) -> None:
        """Поиск идёт от самых частых предметов к редким. Где начинается и кончается нужная середина, ищем делением пополам."""
        @cache
        def count_lots(start: int) -> int:
            items = self.reader.ask(lambda reader: self._search(reader, game.app_id, start)).items
            return items[0].lots if items else 0

        most = self.lots[-1] * (VARIANTS if game.app_id == GameOptions.CS.app_id else 1)
        total = self.reader.ask(lambda reader: self._search(reader, game.app_id, 0)).total
        if total <= SMALL_GAME:
            game.first, game.total = 0, total
            return
        pages = range(0, total, SEARCH_PAGE)
        first = bisect_left(pages, True, key=lambda start: count_lots(start) <= most)
        last = bisect_left(pages, True, key=lambda start: count_lots(start) < self.lots[0])
        game.first = max(0, first - 1) * SEARCH_PAGE  # нужные предметы бывают уже в конце предыдущей страницы
        game.total = min(total, last * SEARCH_PAGE) - game.first

    def _check_all(self, game: ParsedGameRead, items: list[FoundItem]) -> bool:
        """Проверяет предметы и возвращает, было ли среди них что проверять."""
        cheap = max(self.settings.min_price, get_junk_price(self.items.get_market_minimum()))
        known = self.items.get_with_sales(game.app_id, datetime.now(UTC) - SALES_LIFETIME)
        end, wallet = game.next_start + len(items), self.items.get_wallet()
        wanted = {
            number: item for number, item in enumerate(items, game.next_start + 1)
            if item.name not in known and self._is_interesting(item, cheap)
        }

        def load_page(reader: Any, number: int) -> list[Variant]:
            item = wanted[number]
            self.show('Изучаю цену и продажи', item=ItemKey(game.app_id, item.name), look=item.look, number=number, total=game.total)
            return self._load_variants(reader.market, game.app_id, item)

        def load_book(reader: Any, number: int) -> list[Variant] | Errand:
            """Через прокси начинаем со стакана: его дают всем. Продажи дают не всем, поэтому узнаём их, только если можно заработать."""
            item = wanted[number]
            if item.has_wear:
                return Errand(Desk.PAGES, load_page)
            self.show('Изучаю цену и продажи', item=ItemKey(game.app_id, item.name), look=item.look, number=number, total=game.total)
            book = reader.market.get_order_book(game.app_id, item.name)
            if book is None or not is_gap_wide(book, wallet):
                return [Variant(name=item.name, look=item.look, book=book)]
            return Errand(Desk.PAGES, partial(load_sales, book))

        def load_sales(book: OrderBook, reader: Any, number: int) -> list[Variant]:
            item = wanted[number]
            return [Variant(name=item.name, look=item.look, history=reader.market.get_price_history(game.app_id, item.name), book=book)]

        load, desk = (load_book, Desk.BOOKS) if isinstance(self.reader, GuestPool) else (load_page, Desk.PAGES)
        left = set(wanted)

        def finish(number: int) -> None:
            left.discard(number)
            game.next_start = min(left, default=end + 1) - 1  # всё до этого места уже проверено
            self.items.save_game(game)  # счётчик в кабинете идёт по предметам

        unfinished: dict[int, list[Variant]] = {}
        for number, answer in self.reader.read(load, wanted, desk):
            with self.patience.attempt(wanted[number].name):
                variants = unwrap(answer)
                if any(self._needs_book(game.app_id, variant) for variant in variants):
                    unfinished[number] = variants
                    continue  # сохраним, когда узнаем всё: иначе после остановки сочли бы его проверенным
                self._save(game.app_id, variants)
            finish(number)

        books: dict[str, OrderBook] = {}
        names = [variant.name for variants in unfinished.values() for variant in variants if self._needs_book(game.app_id, variant)]
        for name, answer in self.reader.read(lambda reader, name: reader.market.get_order_book(game.app_id, name), names, Desk.BOOKS):
            with self.patience.attempt(name):
                books[name] = unwrap(answer)
        for number, variants in unfinished.items():
            self._save(game.app_id, [variant.model_copy(update={'book': variant.book or books.get(variant.name)}) for variant in variants])
            finish(number)
        game.next_start = end
        return bool(wanted)

    def _is_interesting(self, item: FoundItem, cheap: int) -> bool:
        if item.has_wear:  # цена в строке — у самой дешёвой степени износа, остальные могут стоить намного больше
            return self.lots[0] <= item.lots <= self.lots[-1] * VARIANTS
        price = item.get_price(Currency.RUB)
        return item.lots in self.lots and (price is None or price > cheap)

    def _load_variants(self, market: SteamMarket, app_id: str, item: FoundItem) -> list[Variant]:
        if self.are_pages_limited:
            return [Variant(name=item.name, look=item.look, history=market.get_price_history(app_id, item.name))]
        try:
            return market.get_variants(app_id, item.group or item.name)
        except TooManyRequests:
            self.are_pages_limited = isinstance(self.reader, AccountReader)  # дальше без страниц: сначала продажи, потом цена
            raise

    def _needs_book(self, app_id: str, variant: Variant) -> bool:
        """На странице стакан есть не у всех. Спрашиваем его отдельно, только если на предмете можно заработать."""
        return variant.book is None and variant.history is not None and self.items.can_pay_off(app_id, variant.history)

    def _save(self, app_id: str, variants: list[Variant]) -> None:
        self.items.save_found(app_id, variants)
        for variant in variants:
            if variant.book:
                PriceService.save(app_id, variant.name, variant.book)
            if variant.history:
                self.items.save_history(app_id, variant.name, variant.history, variant.book)
