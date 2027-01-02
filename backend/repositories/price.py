from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models import Price
from repositories.base import BaseRepository


class PriceRepository(BaseRepository[Price]):
    def __init__(self, session: Session):
        super().__init__(session, Price)

    def get_fresh(self, app_id: str, name: str, since: datetime) -> Price | None:
        query = select(Price).where(Price.app_id == app_id, Price.name == name, Price.checked_at >= since)
        return self.session.scalars(query).first()

    def save(self, app_id: str, name: str, values: dict) -> None:
        stmt = insert(Price).values(app_id=app_id, name=name, **values)
        self.session.execute(stmt.on_conflict_do_update(index_elements=['app_id', 'name'], set_=values))
