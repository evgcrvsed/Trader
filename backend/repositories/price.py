from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models import Price
from repositories.base import BaseRepository

EXACT_LIFETIME = timedelta(days=4)  # до этого срока точная цена лучше свежей примерной: заявки сверяем точно хотя бы раз в три дня


class PriceRepository(BaseRepository[Price]):
    def __init__(self, session: Session):
        super().__init__(session, Price)

    def get_fresh(self, app_id: str, name: str, since: datetime) -> Price | None:
        """Точная цена, по которой можно торговать."""
        query = select(Price).where(
            Price.app_id == app_id, Price.name == name, Price.checked_at >= since, Price.is_rough.is_(False),
        )
        return self.session.scalars(query).first()

    def save(self, app_id: str, name: str, values: dict) -> None:
        stmt = insert(Price).values(app_id=app_id, name=name, **values)
        can_replace = or_(Price.is_rough, Price.checked_at < datetime.now(UTC) - EXACT_LIFETIME) if values['is_rough'] else None
        self.session.execute(stmt.on_conflict_do_update(index_elements=['app_id', 'name'], set_=values, where=can_replace))
