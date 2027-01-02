from datetime import UTC, datetime

from sqlalchemy import Text, cast, func, select, true, update
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.orm import Session

from models import Inventory
from repositories.base import BaseRepository

LONG_AGO = datetime.fromtimestamp(0, UTC)


class InventoryRepository(BaseRepository[Inventory]):
    def __init__(self, session: Session, account_id: int):
        super().__init__(session, Inventory)
        self.account_id = account_id

    def get_fresh(self, app_id: str, since: datetime) -> Inventory | None:
        return self.session.scalars(select(Inventory).where(*self._is(app_id), Inventory.loaded_at >= since)).first()

    def get_last(self, app_id: str) -> dict[str, dict]:
        """Предметы из последнего снимка, сколько бы ему ни было лет."""
        return self.session.scalar(select(Inventory.items).where(*self._is(app_id))) or {}

    def get_all_names(self) -> set[tuple[str, str]]:
        """Что лежит во всех инвентарях по последним снимкам: номер игры и название."""
        item = func.jsonb_each(Inventory.items).table_valued('key', 'value')
        name = cast(item.c.value, JSONB)['name'].astext
        query = select(Inventory.app_id, name).select_from(Inventory).join(item, true()).where(Inventory.account_id == self.account_id)
        return {tuple(row) for row in self.session.execute(query)}

    def save(self, app_id: str, items: dict, loaded_at: datetime) -> None:
        values = {'items': items, 'loaded_at': loaded_at}
        stmt = insert(Inventory).values(account_id=self.account_id, app_id=app_id, **values)
        self.session.execute(stmt.on_conflict_do_update(index_elements=['account_id', 'app_id'], set_=values))

    def remove_item(self, app_id: str, asset_id: str) -> None:
        rest = Inventory.items.op('-')(cast(asset_id, Text))
        self.session.execute(update(Inventory).where(*self._is(app_id)).values(items=rest))

    def forget(self, app_id: str) -> None:
        """Снимок остаётся, но считается старым: в следующий раз инвентарь прочитаем заново."""
        self.session.execute(update(Inventory).where(*self._is(app_id)).values(loaded_at=LONG_AGO))

    def _is(self, app_id: str) -> tuple:
        return Inventory.account_id == self.account_id, Inventory.app_id == app_id
