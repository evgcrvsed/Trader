from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from models import MarketGame
from repositories.base import BaseRepository


class MarketGameRepository(BaseRepository[MarketGame]):
    def __init__(self, session: Session):
        super().__init__(session, MarketGame)

    def replace_all(self, rows: list[dict]) -> None:
        self.session.execute(delete(MarketGame))
        self.add_missing(rows)

    def get_biggest_first(self) -> list[MarketGame]:
        return list(self.session.scalars(select(MarketGame).order_by(MarketGame.items.desc().nulls_last(), MarketGame.title)).all())

    def get_date(self) -> datetime | None:
        """Когда список читали."""
        return self.session.scalar(select(func.max(MarketGame.seen_at)))
