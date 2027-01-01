from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models import Courier, CourierLot, CourierPurchase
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
        query = select(Courier.name).where(is_old, Courier.has_gems.is_not(False)).order_by(Courier.checked_at.nulls_first())
        return self.session.scalar(query.limit(1))

    def update(self, name: str, **values: Any) -> None:
        self.session.execute(update(Courier).where(Courier.name == name).values(**values))


class CourierLotRepository(BaseRepository[CourierLot]):
    def __init__(self, session: Session):
        super().__init__(session, CourierLot)

    def replace(self, courier: str, rows: list[dict]) -> None:
        ids = [row['listing_id'] for row in rows]
        self.session.execute(delete(CourierLot).where(CourierLot.courier == courier, CourierLot.listing_id.not_in(ids)))
        if rows:
            stmt = insert(CourierLot)
            self.session.execute(stmt.on_conflict_do_update(index_elements=['listing_id'], set_={'price': stmt.excluded.price, 'fee': stmt.excluded.fee}), rows)

    def mark_announced(self, listing_ids: list[str]) -> None:
        self.session.execute(update(CourierLot).where(CourierLot.listing_id.in_(listing_ids)).values(is_announced=True))

    def get_gems(self) -> set[str]:
        return set(self.session.scalars(select(func.jsonb_array_elements_text(CourierLot.gems)).distinct()).all())

    def get_with_icons(self) -> list[tuple[CourierLot, str]]:
        query = select(CourierLot, Courier.icon).join(Courier, Courier.name == CourierLot.courier)
        return [tuple(row) for row in self.session.execute(query)]


class CourierPurchaseRepository(BaseRepository[CourierPurchase]):
    def __init__(self, session: Session):
        super().__init__(session, CourierPurchase)

    def count_since(self, since: datetime) -> int:
        return self.session.scalar(select(func.count()).where(CourierPurchase.bought_at >= since))

    def get_newest_first(self) -> list[CourierPurchase]:
        return list(self.session.scalars(select(CourierPurchase).order_by(CourierPurchase.bought_at.desc())).all())
