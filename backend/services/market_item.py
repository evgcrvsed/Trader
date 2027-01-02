from collections.abc import Collection, Iterable
from datetime import UTC, datetime, timedelta

from db.session import get_db
from domain.demand import BUSY_SALES, WARM_SALES
from domain.flips import get_highest_order, get_order_price
from domain.links import get_title
from domain.orders import MIN_YEAR_SALES
from domain.replay import Replay, replay
from domain.sales import YEAR, get_fair_price, summarize
from models import MarketItem, Price
from repositories.market_game import MarketGameRepository
from repositories.market_item import MarketItemRepository, ParsedGameRepository
from repositories.price import PriceRepository
from schemas.market_item import ItemKey, MarketGameRead, MarketItemRead, ParsedGameRead
from schemas.settings import ParserSettings
from services.price import CHEAPEST_ITEM
from steam.models import Currency, GameOptions
from steam.schemas import NO_SELLERS, FoundItem, OrderBook, PriceHistory, Variant, WalletInfo


RESCAN_EVERY = timedelta(days=1)  # цены на маркете меняются, поэтому собранное обновляем
ARCHIVE_EVERY = timedelta(days=30)  # а игры, где ничего стоящего не нашлось, лежат в архиве и ждут дольше


class MarketItemService:
    """Предметы игр, которые собрал парсер. Они остаются в базе, даже если игру собирают заново."""

    # Игры

    def get_games(self) -> list[ParsedGameRead]:
        with get_db() as session:
            return [ParsedGameRead.model_validate(game) for game in ParsedGameRepository(session).get_all()]

    def get_game(self, app_id: str) -> ParsedGameRead:
        with get_db() as session:
            game = ParsedGameRepository(session).get_by_id(app_id)
            return ParsedGameRead.model_validate(game) if game else ParsedGameRead(app_id=app_id)

    def get_market_games(self) -> list[MarketGameRead]:
        """Все игры, у которых есть предметы на маркете, сначала самые большие."""
        with get_db() as session:
            return [MarketGameRead.model_validate(game) for game in MarketGameRepository(session).get_biggest_first()]

    def are_market_games_old(self, since: datetime) -> bool:
        with get_db() as session:
            seen_at = MarketGameRepository(session).get_date()
        return seen_at is None or seen_at < since

    def save_market_games(self, games: Iterable[MarketGameRead]) -> None:
        """Игры без предметов не нужны: собирать в них нечего."""
        now = datetime.now(UTC)
        with get_db() as session:
            MarketGameRepository(session).replace_all([game.model_dump() | {'seen_at': now} for game in games if game.items != 0])

    def get_games_to_scan(self, settings: ParserSettings) -> list[str]:
        """Какие игры собирает парсер."""
        if not settings.everywhere:
            return settings.games
        return list(dict.fromkeys([*settings.games, *(game.app_id for game in self.get_market_games())]))

    def get_next_game(self, app_ids: Iterable[str], portion: int, stuck: str = '') -> ParsedGameRead | None:
        """Какую игру собирать дальше: сначала каждую понемногу, потом ту, где выгодное попадается чаще, потом те, что пора обновить.

        stuck — игра, на которой споткнулись: она пропускает остальных вперёд.
        """
        saved, good, now = {game.app_id: game for game in self.get_games()}, self.count_good(), datetime.now(UTC)

        def get_place(game: ParsedGameRead) -> tuple[bool, bool, bool, float]:
            is_tried = game.next_start >= portion
            success = good.get(game.app_id, 0) / max(game.next_start, 1)
            return game.app_id == stuck, game.parsed_at is not None, is_tried, -success

        games = [saved.get(app_id) or ParsedGameRead(app_id=app_id) for app_id in app_ids]
        waiting = [
            game for game in games
            if game.parsed_at is None or game.parsed_at < now - (RESCAN_EVERY if good.get(game.app_id) else ARCHIVE_EVERY)
        ]
        found = min(waiting, key=get_place, default=None)
        if found and found.parsed_at:  # собираем заново
            return found.model_copy(update={'next_start': 0, 'parsed_at': None})
        return found

    def save_game(self, game: ParsedGameRead) -> None:
        with get_db() as session:
            ParsedGameRepository(session).save(game.app_id, game.model_dump(exclude={'app_id'}))

    def restart(self, app_id: str) -> None:
        """Собрать игру заново. Прежние цифры остаются, пока не узнаем новые: по ним держатся заявки на покупку."""
        with get_db() as session:
            ParsedGameRepository(session).save(app_id, {'next_start': 0, 'parsed_at': None})
            MarketItemRepository(session).make_sales_old(app_id, datetime.now(UTC) - YEAR)

    # Предметы

    def add(self, app_id: str, names: list[str]) -> None:
        with get_db() as session:
            MarketItemRepository(session).add_missing([{'app_id': app_id, 'name': name} for name in names])

    def save_found(self, app_id: str, items: Iterable[FoundItem | Variant]) -> None:
        rows = [
            {'app_id': app_id, 'name': item.name, 'title': get_title(app_id, item.name), 'kind': item.look.kind, 'icon': item.look.icon}
            for item in items
        ]
        if rows:
            with get_db() as session:
                MarketItemRepository(session).save_all(rows)

    def get_looks(self, keys: Collection[ItemKey]) -> dict[ItemKey, tuple[str, str]]:
        """Название и картинка предметов, которые уже встречались."""
        with get_db() as session:
            return MarketItemRepository(session).get_looks(keys) if keys else {}

    def can_pay_off(self, app_id: str, history: PriceHistory) -> bool:
        """Нужна ли его цена: берут не слишком часто и за год хоть раз отдали так дёшево, чтобы перепродажа окупилась."""
        sold = summarize(history.points, datetime.now(UTC)).sold
        return sold <= BUSY_SALES and self._replay(app_id, history).trades > 0

    def save_history(self, app_id: str, name: str, history: PriceHistory, book: OrderBook | None) -> None:
        now = datetime.now(UTC)
        past = self._replay(app_id, history, book) if book else Replay()
        values = summarize(history.points, now)._asdict() | {
            'history': [[int(point.time.timestamp()), point.price, point.count] for point in history.points if point.time >= now - YEAR],
            'trades': past.trades,
            'trades_profit': past.profit,
            'sold_checked_at': now,
        }
        with get_db() as session:
            MarketItemRepository(session).update(app_id, name, values)

    def _replay(self, app_id: str, history: PriceHistory, book: OrderBook | None = None) -> Replay:
        """Прошлый год с такой же выгодной заявкой, как сейчас. Без стакана — с самой высокой, которая ещё окупается."""
        now, wallet = datetime.now(UTC), self.get_wallet()
        sales = summarize(history.points, now)
        sale_price = get_fair_price(sales.usual_price, sales.year_price)
        if not sale_price:
            return Replay()
        if book:
            sale_price = min(sale_price, book.sell_order - 1)
        cost = highest = get_highest_order(sale_price, wallet)
        if book:
            cost = get_order_price(app_id, book.buy_order, sale_price, wallet)
        if cost > highest:  # первое место в очереди уже слишком дорогое
            return Replay()
        return replay(history.points, now, timedelta(days=GameOptions.get_hold_days(app_id)), cost, sale_price, wallet)

    def mark_checked(self, app_id: str, name: str) -> None:
        """Отмечаем до запроса: если Steam на предмете споткнётся, вернёмся к нему нескоро."""
        self.add(app_id, [name])
        with get_db() as session:
            MarketItemRepository(session).update(app_id, name, {'sold_checked_at': datetime.now(UTC)})

    def get_with_sales(self, app_id: str, since: datetime) -> set[str]:
        """Предметы, у которых продажи недавно уже узнавали."""
        with get_db() as session:
            return MarketItemRepository(session).get_with_sales(app_id, since)

    def get_old(self, app_id: str, before: datetime, limit: int) -> list[str]:
        """Предметы, о продажах которых давно не узнавали, сначала самые забытые."""
        with get_db() as session:
            return MarketItemRepository(session).get_old(app_id, before, limit)

    def get_market_minimum(self) -> int:
        """Минимум маркета, каким его последний раз видел бот."""
        with get_db() as session:
            banana = PriceRepository(session).get_by_id(CHEAPEST_ITEM)
            return banana.sell_order if banana and banana.sell_order != NO_SELLERS else 0

    def get_wallet(self) -> WalletInfo:
        """Комиссии по последнему известному минимуму: кабинету незачем ради них ходить в Steam."""
        return WalletInfo(currency=Currency.RUB, market_minimum=self.get_market_minimum() // 3)

    def count_priced(self, app_id: str | None) -> int:
        """У скольких предметов известна цена. Без app_id — во всех играх."""
        with get_db() as session:
            return MarketItemRepository(session).count_priced(app_id)

    def count_good(self) -> dict[str, int]:
        """Сколько в каждой игре предметов, которые окупаются и которые хотя бы раз в неделю покупают."""
        with get_db() as session:
            return MarketItemRepository(session).count_good(WARM_SALES)

    def get_candidates(self, app_ids: Collection[str] | None) -> list[MarketItemRead]:
        """Предметы, которые закупке подходят по продажам, остальное решает цена. Без app_ids — во всех играх."""
        with get_db() as session:
            return [read(*row) for row in MarketItemRepository(session).get_candidates(app_ids, MIN_YEAR_SALES, WARM_SALES)]

    def get_priced(
        self, app_id: str | None, names: Collection[str] | None = None, is_tested: bool = False, min_sold: int = 0,
    ) -> list[MarketItemRead]:
        """Предметы игры, у которых уже известна цена. С names — только эти, без app_id — во всех играх."""
        with get_db() as session:
            return [read(*row) for row in MarketItemRepository(session).get_priced(app_id, names, is_tested, min_sold)]


def read(item: MarketItem, price: Price) -> MarketItemRead:
    """Предмет вместе с ценой."""
    shown = MarketItemRead.model_validate(item)
    for field in ('buy_order', 'sell_order', 'orders_count', 'sellers_count', 'checked_at', 'is_rough'):
        setattr(shown, field, getattr(price, field))
    return shown
