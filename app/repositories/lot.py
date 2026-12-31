from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from models import Lot
from repositories.base import BaseRepository


class LotRepository(BaseRepository[Lot]):
    def __init__(self, session: Session):
        super().__init__(session, Lot)

    def get_sorted(self) -> list[Lot]:
        return list(self.session.scalars(select(Lot).order_by(Lot.price.desc(), Lot.name)).all())

    def replace_all(self, account_id: int, rows: list[dict]) -> None:
        self.session.execute(delete(Lot).where(Lot.account_id == account_id))
        self.add_missing(rows)

    def set_confirmed(self, listing_ids: set[str]) -> None:
        self.session.execute(update(Lot).where(Lot.listing_id.in_(listing_ids)).values(is_waiting=False))
