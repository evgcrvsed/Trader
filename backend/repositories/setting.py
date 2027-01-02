from typing import Any

from sqlalchemy.orm import Session

from models import Setting
from repositories.base import BaseRepository


class SettingRepository(BaseRepository[Setting]):
    def __init__(self, session: Session):
        super().__init__(session, Setting)

    def save(self, name: str, value: Any) -> None:
        self.session.merge(Setting(name=name, value=value))
