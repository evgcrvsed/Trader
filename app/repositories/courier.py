from datetime import datetime

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models import Courier, CourierLot
from repositories.base import BaseRepository


class CourierRepository(BaseRepository[Courier]):
    def __init__(self, session: Session):
        super().__init__(session, Courier)

    def replace_list(self, icons: dict[str, str], now: datetime) -> None:
        stmt = insert(Courier)
        shown = {'icon': stmt.excluded.icon, 'listed_at': stmt.excluded.listed_at}
        rows = [{'name': name, 'icon': icon, 'listed_at': now} for name, icon in icons.items()]
        self.session.execute(stmt.on_conflict_do_update(index_elements=['name'], set_=shown), rows)
        self.session.execute(delete(Courier).where(Courier.listed_at < now))

    def get_last_listed(self) -> datetime | None:
        return self.session.scalar(select(func.max(Courier.listed_at)))

    def get_next(self, since: datetime) -> str | None:
        is_old = or_(Courier.checked_at.is_(None), Courier.checked_at < since)
        return self.session.scalar(select(Courier.name).where(is_old).order_by(Courier.checked_at.nulls_first()).limit(1))

    def mark_checked(self, name: str, now: datetime) -> None:
        self.session.execute(update(Courier).where(Courier.name == name).values(checked_at=now))


class CourierLotRepository(BaseRepository[CourierLot]):
    def __init__(self, session: Session):
        super().__init__(session, CourierLot)

    def replace(self, courier: str, rows: list[dict]) -> None:
        ids = [row['listing_id'] for row in rows]
        self.session.execute(delete(CourierLot).where(CourierLot.courier == courier, CourierLot.listing_id.not_in(ids)))
        if rows:
            stmt = insert(CourierLot)
            self.session.execute(stmt.on_conflict_do_update(index_elements=['listing_id'], set_={'price': stmt.excluded.price}), rows)

    def get_gems(self) -> set[str]:
        return set(self.session.scalars(select(func.jsonb_array_elements_text(CourierLot.gems)).distinct()).all())

    def get_with_icons(self) -> list[tuple[CourierLot, str]]:
        query = select(CourierLot, Courier.icon).join(Courier, Courier.name == CourierLot.courier)
        return [tuple(row) for row in self.session.execute(query)]
