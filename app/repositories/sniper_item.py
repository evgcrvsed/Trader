from datetime import datetime

from sqlalchemy import func, or_, select, tuple_, update
from sqlalchemy.orm import Session

from models import SniperItem
from repositories.base import BaseRepository
from schemas.sniper_item import ItemStatus

CHUNK = 500


class SniperItemRepository(BaseRepository[SniperItem]):
    def __init__(self, session: Session):
        super().__init__(session, SniperItem)

    def get_with_orders(self) -> list[SniperItem]:
        return self._all(select(SniperItem).where(SniperItem.status == ItemStatus.LISTING))

    def get_orders_to_check(self, limit: int, checked_before: datetime) -> list[SniperItem]:
        """Заявки, которые дольше всех не проверяли."""
        stmt = select(SniperItem).where(SniperItem.status == ItemStatus.LISTING, self._is_stale(checked_before))
        return self._all(stmt.order_by(SniperItem.checked_at.nulls_first(), SniperItem.id).limit(limit))

    def get_candidates(self, limit: int, checked_before: datetime) -> list[SniperItem]:
        """Предметы без заявки. Сначала те, где в прошлый раз спред был больше."""
        stmt = select(SniperItem).where(SniperItem.status == ItemStatus.IDLE, self._is_stale(checked_before))
        return self._all(stmt.order_by(SniperItem.kf.desc().nulls_last(), SniperItem.id).limit(limit))

    def get_by_names(self, keys: list[tuple[str, str]]) -> list[SniperItem]:
        found = []
        for start in range(0, len(keys), CHUNK):
            part = keys[start:start + CHUNK]
            found += self._all(select(SniperItem).where(tuple_(SniperItem.game_id, SniperItem.name).in_(part)))
        return found

    def get_game_ids(self) -> list[str]:
        return list(self.session.scalars(select(SniperItem.game_id).distinct().order_by(SniperItem.game_id)).all())

    def update(self, item_id: int, values: dict) -> None:
        self.session.execute(update(SniperItem).where(SniperItem.id == item_id).values(**values))

    def count(self) -> int:
        return self.session.scalar(select(func.count()).select_from(SniperItem))

    def _all(self, stmt) -> list[SniperItem]:
        return list(self.session.scalars(stmt).all())

    @staticmethod
    def _is_stale(checked_before: datetime):
        return or_(SniperItem.checked_at.is_(None), SniperItem.checked_at < checked_before)
