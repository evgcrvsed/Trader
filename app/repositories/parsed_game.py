from sqlalchemy import select
from sqlalchemy.orm import Session

from models import ParsedGame, ParsedItem
from repositories.base import BaseRepository


class ParsedGameRepository(BaseRepository[ParsedGame]):
    def __init__(self, session: Session):
        super().__init__(session, ParsedGame)


class ParsedItemRepository(BaseRepository[ParsedItem]):
    def __init__(self, session: Session):
        super().__init__(session, ParsedItem)

    def get_urls(self, app_id: str) -> list[str]:
        stmt = select(ParsedItem.url).where(ParsedItem.app_id == app_id).order_by(ParsedItem.id)
        return list(self.session.scalars(stmt).all())
