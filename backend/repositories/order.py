from typing import Any

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from models import Order
from repositories.base import BaseRepository


class OrderRepository(BaseRepository[Order]):
    def __init__(self, session: Session):
        super().__init__(session, Order)

    def get_of(self, account_id: int) -> list[Order]:
        return list(self.session.scalars(select(Order).where(Order.account_id == account_id).order_by(Order.id)).all())

    def get_standing(self, account_id: int) -> list[Order]:
        query = select(Order).where(Order.account_id == account_id, Order.closed_at.is_(None)).order_by(Order.id)
        return list(self.session.scalars(query).all())

    def get_closed(self, account_id: int, order_ids: set[str]) -> list[Order]:
        """Закрытые с такими номерами и те, чей номер мы так и не узнали."""
        query = select(Order).where(
            Order.account_id == account_id, Order.closed_at.is_not(None), or_(Order.order_id.in_(order_ids), Order.order_id.is_(None)),
        )
        return list(self.session.scalars(query).all())

    def update(self, id_: int, **values: Any) -> None:
        self.session.execute(update(Order).where(Order.id == id_).values(**values))
