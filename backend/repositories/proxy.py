from sqlalchemy import select
from sqlalchemy.orm import Session

from models import Proxy
from repositories.base import BaseRepository


class ProxyRepository(BaseRepository[Proxy]):
    def __init__(self, session: Session):
        super().__init__(session, Proxy)

    def get_sorted(self) -> list[Proxy]:
        return list(self.session.scalars(select(Proxy).order_by(Proxy.id)).all())
