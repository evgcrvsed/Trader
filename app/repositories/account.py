from sqlalchemy import select
from sqlalchemy.orm import Session

from models import Account
from repositories.base import BaseRepository


class AccountRepository(BaseRepository[Account]):
    def __init__(self, session: Session):
        super().__init__(session, Account)

    def get_by_login(self, login: str) -> Account | None:
        return self.session.scalars(select(Account).where(Account.login == login)).first()

    def get_sorted(self) -> list[Account]:
        return list(self.session.scalars(select(Account).order_by(Account.id)).all())
