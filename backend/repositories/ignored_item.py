from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models import IgnoredItem
from repositories.base import BaseRepository


class IgnoredItemRepository(BaseRepository[IgnoredItem]):
    def __init__(self, session: Session):
        super().__init__(session, IgnoredItem)

    def save(self, market_hash_name: str, values: dict) -> None:
        stmt = insert(IgnoredItem).values(market_hash_name=market_hash_name, **values)
        self.session.execute(stmt.on_conflict_do_update(index_elements=['app_id', 'market_hash_name'], set_=values))

    def forget(self, app_id: str, market_hash_name: str) -> None:
        self.session.execute(delete(IgnoredItem).where(IgnoredItem.app_id == app_id, IgnoredItem.market_hash_name == market_hash_name))

    def get_active(self, now: datetime) -> list[IgnoredItem]:
        query = select(IgnoredItem).where(IgnoredItem.until > now).order_by(IgnoredItem.market_hash_name)
        return list(self.session.scalars(query).all())

    def get_active_keys(self, now: datetime) -> set[tuple[str, str]]:
        query = select(IgnoredItem.app_id, IgnoredItem.market_hash_name).where(IgnoredItem.until > now)
        return {tuple(row) for row in self.session.execute(query)}
