from datetime import datetime

from sqlalchemy import and_, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models import MarketItem, ParsedGame, Price
from repositories.base import BaseRepository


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

    def count_profitable(self, app_id: str) -> int:
        query = select(func.count()).select_from(MarketItem).where(MarketItem.app_id == app_id, MarketItem.trades_profit > 0)
        return self.session.scalar(query)

    def get_with_sales(self, app_id: str, since: datetime) -> set[str]:
        query = select(MarketItem.name).where(MarketItem.app_id == app_id, MarketItem.sold_checked_at >= since)
        return set(self.session.scalars(query).all())

    def get_old(self, app_id: str, before: datetime, limit: int) -> list[str]:
        query = select(MarketItem.name).where(MarketItem.app_id == app_id, MarketItem.sold_checked_at < before)
        return list(self.session.scalars(query.order_by(MarketItem.sold_checked_at, MarketItem.name).limit(limit)).all())

    def get_priced(self, app_id: str, name: str | None = None) -> list[tuple[MarketItem, Price]]:
        same_item = and_(Price.app_id == MarketItem.app_id, Price.name == MarketItem.name)
        query = select(MarketItem, Price).join(Price, same_item)
        query = query.where(MarketItem.app_id == app_id, MarketItem.sold_checked_at.is_not(None))
        if name is not None:
            query = query.where(MarketItem.name == name)
        return [tuple(row) for row in self.session.execute(query)]

    def make_sales_old(self, app_id: str, checked_at: datetime) -> None:
        is_known = MarketItem.sold_checked_at.is_not(None)
        self.session.execute(update(MarketItem).where(MarketItem.app_id == app_id, is_known).values(sold_checked_at=checked_at))

    def update(self, app_id: str, name: str, values: dict) -> None:
        stmt = update(MarketItem).where(MarketItem.app_id == app_id, MarketItem.name == name)
        self.session.execute(stmt.values(**values))
