from sqlalchemy import select
from sqlalchemy.orm import Session

from models import CardGame
from repositories.base import BaseRepository


class CardGameRepository(BaseRepository[CardGame]):
    def __init__(self, session: Session, account_id: int):
        super().__init__(session, CardGame)
        self.account_id = account_id

    def get_own(self) -> list[CardGame]:
        query = select(CardGame).where(CardGame.account_id == self.account_id).order_by(CardGame.hours.desc(), CardGame.name)
        return list(self.session.scalars(query).all())
