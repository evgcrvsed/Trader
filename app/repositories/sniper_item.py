from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from models import SniperItem
from repositories.base import BaseRepository


class SniperItemRepository(BaseRepository[SniperItem]):
    def __init__(self, session: Session):
        super().__init__(session, SniperItem)

    def get_queue(self) -> list[SniperItem]:
        stmt = select(SniperItem).where(~SniperItem.in_trash).order_by(SniperItem.id)
        return list(self.session.scalars(stmt).all())

    def update(self, item_id: int, values: dict) -> None:
        self.session.execute(update(SniperItem).where(SniperItem.id == item_id).values(**values))

    def count(self) -> int:
        return self.session.scalar(select(func.count()).select_from(SniperItem))
