from collections.abc import Collection
from datetime import datetime

from sqlalchemy import and_, func, or_, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models import MarketItem, ParsedGame, Price
from repositories.base import BaseRepository
from schemas.market_item import ItemKey
from steam.models import GameOptions

SAME_ITEM = and_(Price.app_id == MarketItem.app_id, Price.name == MarketItem.name)


class ParsedGameRepository(BaseRepository[ParsedGame]):
    def __init__(self, session: Session):
        super().__init__(session, ParsedGame)

    def save(self, app_id: str, values: dict) -> None:
        stmt = insert(ParsedGame).values(app_id=app_id, **values)
        self.session.execute(stmt.on_conflict_do_update(index_elements=['app_id'], set_=values))


class MarketItemRepository(BaseRepository[MarketItem]):
    def __init__(self, session: Session):
        super().__init__(session, MarketItem)

    def save_all(self, rows: list[dict]) -> None:
        stmt = insert(MarketItem)
        look = {name: stmt.excluded[name] for name in ('title', 'kind', 'icon')}
        self.session.execute(stmt.on_conflict_do_update(index_elements=['app_id', 'name'], set_=look), rows)

    def get_looks(self, keys: Collection[ItemKey]) -> dict[ItemKey, tuple[str, str]]:
        """Название и картинка предметов, которые уже встречались."""
        key = tuple_(MarketItem.app_id, MarketItem.name)
        query = select(MarketItem.app_id, MarketItem.name, MarketItem.title, MarketItem.icon).where(key.in_(keys))
        return {ItemKey(app_id, name): (title, icon) for app_id, name, title, icon in self.session.execute(query)}

    def get_with_sales(self, app_id: str, since: datetime) -> set[str]:
        query = select(MarketItem.name).where(MarketItem.app_id == app_id, MarketItem.sold_checked_at >= since)
        return set(self.session.scalars(query).all())

    def get_old(self, app_id: str, before: datetime, limit: int) -> list[str]:
        query = select(MarketItem.name).where(MarketItem.app_id == app_id, MarketItem.sold_checked_at < before)
        return list(self.session.scalars(query.order_by(MarketItem.sold_checked_at, MarketItem.name).limit(limit)).all())

    def get_priced(
        self, app_id: str | None, names: Collection[str] | None = None, is_tested: bool = False, min_sold: int = 0,
    ) -> list[tuple[MarketItem, Price]]:
        """Без app_id — во всех играх. is_tested — только те, что окупились бы в прошлом году."""
        query = select(MarketItem, Price).join(Price, SAME_ITEM).where(MarketItem.sold_checked_at.is_not(None))
        if app_id is not None:
            query = query.where(MarketItem.app_id == app_id)
        if names is not None:
            query = query.where(MarketItem.name.in_(names))
        if is_tested:
            query = query.where(MarketItem.trades_profit > 0)
        if min_sold:
            query = query.where(MarketItem.sold >= min_sold)
        return [tuple(row) for row in self.session.execute(query)]

    def get_candidates(self, app_ids: Collection[str] | None, min_year: int, min_sold: int) -> list[tuple[MarketItem, Price]]:
        """Что могла бы взять закупка. В TF2 купленное сразу продают, поэтому там довольно и редких продаж."""
        is_tf2 = and_(MarketItem.app_id == GameOptions.TF2.app_id, MarketItem.sold > 0)
        is_proven = and_(MarketItem.trades_profit > 0, MarketItem.sold >= min_sold)
        query = select(MarketItem, Price).join(Price, SAME_ITEM).where(MarketItem.sold_year >= min_year, or_(is_tf2, is_proven))
        if app_ids is not None:
            query = query.where(MarketItem.app_id.in_(app_ids))
        return [tuple(row) for row in self.session.execute(query)]

    def count_priced(self, app_id: str | None) -> int:
        query = select(func.count()).select_from(MarketItem).join(Price, SAME_ITEM).where(MarketItem.sold_checked_at.is_not(None))
        return self.session.scalar(query if app_id is None else query.where(MarketItem.app_id == app_id))

    def count_good(self, min_sold: int) -> dict[str, int]:
        """Сколько в каждой игре предметов, которые окупились бы в прошлом году и которые до сих пор покупают."""
        query = select(MarketItem.app_id, func.count()).where(MarketItem.trades_profit > 0, MarketItem.sold >= min_sold)
        return dict(self.session.execute(query.group_by(MarketItem.app_id)).tuples().all())

    def make_sales_old(self, app_id: str, checked_at: datetime) -> None:
        is_known = MarketItem.sold_checked_at.is_not(None)
        self.session.execute(update(MarketItem).where(MarketItem.app_id == app_id, is_known).values(sold_checked_at=checked_at))

    def update(self, app_id: str, name: str, values: dict) -> None:
        stmt = update(MarketItem).where(MarketItem.app_id == app_id, MarketItem.name == name)
        self.session.execute(stmt.values(**values))
