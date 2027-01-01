from datetime import datetime

from sqlalchemy import and_, select, update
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

    def get_names(self, app_id: str) -> list[str]:
        return list(self.session.scalars(select(MarketItem.name).where(MarketItem.app_id == app_id)).all())

    def get_with_sales(self, app_id: str, since: datetime) -> set[str]:
        query = select(MarketItem.name).where(MarketItem.app_id == app_id, MarketItem.sold_checked_at >= since)
        return set(self.session.scalars(query).all())

    def get_sold(self, app_id: str, names: list[str]) -> list[int]:
        query = select(MarketItem.sold).where(MarketItem.app_id == app_id, MarketItem.name.in_(names))
        return list(self.session.scalars(query.where(MarketItem.sold_checked_at.is_not(None))).all())

    def get_priced(self, app_id: str) -> list[tuple[MarketItem, Price]]:
        same_item = and_(Price.app_id == MarketItem.app_id, Price.name == MarketItem.name)
        query = select(MarketItem, Price).join(Price, same_item)
        query = query.where(MarketItem.app_id == app_id, MarketItem.sold_checked_at.is_not(None))
        return [tuple(row) for row in self.session.execute(query)]

    def forget_sales(self, app_id: str) -> None:
        self.session.execute(update(MarketItem).where(MarketItem.app_id == app_id).values(sold_checked_at=None))

    def update(self, app_id: str, name: str, values: dict) -> None:
        stmt = update(MarketItem).where(MarketItem.app_id == app_id, MarketItem.name == name)
        self.session.execute(stmt.values(**values))
