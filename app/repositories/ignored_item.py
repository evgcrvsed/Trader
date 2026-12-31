from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models import IgnoredItem
from repositories.base import BaseRepository


class IgnoredItemRepository(BaseRepository[IgnoredItem]):
    def __init__(self, session: Session):
        super().__init__(session, IgnoredItem)

    def save(self, market_hash_name: str, price: int, until: datetime) -> None:
        values = {'price': price, 'until': until}
        stmt = insert(IgnoredItem).values(market_hash_name=market_hash_name, **values)
        self.session.execute(stmt.on_conflict_do_update(index_elements=['market_hash_name'], set_=values))

    def get_active(self, now: datetime) -> list[IgnoredItem]:
        query = select(IgnoredItem).where(IgnoredItem.until > now).order_by(IgnoredItem.market_hash_name)
        return list(self.session.scalars(query).all())

    def get_active_names(self, now: datetime) -> set[str]:
        return set(self.session.scalars(select(IgnoredItem.market_hash_name).where(IgnoredItem.until > now)).all())
