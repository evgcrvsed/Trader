from sqlalchemy import and_, delete, select, update
from sqlalchemy.orm import Session

from models import Lot, MarketItem, Price
from repositories.base import BaseRepository


class LotRepository(BaseRepository[Lot]):
    def __init__(self, session: Session):
        super().__init__(session, Lot)

    def get_sorted(self) -> list[tuple[Lot, Price | None, MarketItem | None]]:
        """Лоты вместе с последней известной ценой предмета и его продажами, сначала дорогие."""
        same_price = and_(Price.app_id == Lot.app_id, Price.name == Lot.name)
        same_item = and_(MarketItem.app_id == Lot.app_id, MarketItem.name == Lot.name, MarketItem.sold_checked_at.is_not(None))
        query = select(Lot, Price, MarketItem).outerjoin(Price, same_price).outerjoin(MarketItem, same_item)
        query = query.order_by(Lot.price.desc(), Lot.name)
        return [tuple(row) for row in self.session.execute(query)]

    def replace_all(self, account_id: int, rows: list[dict]) -> None:
        self.session.execute(delete(Lot).where(Lot.account_id == account_id))
        self.add_missing(rows)

    def remove(self, listing_id: str) -> None:
        self.session.execute(delete(Lot).where(Lot.listing_id == listing_id))

    def set_confirmed(self, listing_ids: set[str]) -> None:
        self.session.execute(update(Lot).where(Lot.listing_id.in_(listing_ids)).values(is_waiting=False))
