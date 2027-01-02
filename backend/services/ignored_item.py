from datetime import UTC, datetime, timedelta

from db.session import get_db
from repositories.ignored_item import IgnoredItemRepository
from schemas.ignored_item import IgnoredItemRead
from steam.schemas import InventoryItem


class IgnoredItemService:
    def ignore(self, item: InventoryItem, price: int, days: int) -> None:
        """Не трогать предмет несколько дней: сейчас он слишком дёшев, но цена может вырасти."""
        values = {
            'app_id': item.app_id,
            **item.look.model_dump(exclude={'details'}),
            'price': price,
            'until': datetime.now(UTC) + timedelta(days=days),
        }
        with get_db() as session:
            IgnoredItemRepository(session).save(item.name, values)

    def delete(self, item_id: int) -> None:
        with get_db() as session:
            repo = IgnoredItemRepository(session)
            if item := repo.get_by_id(item_id):
                repo.delete(item)

    def get_active(self) -> list[IgnoredItemRead]:
        with get_db() as session:
            items = IgnoredItemRepository(session).get_active(datetime.now(UTC))
            return [IgnoredItemRead.model_validate(item) for item in items]

    def get_active_keys(self) -> set[tuple[str, str]]:
        with get_db() as session:
            return IgnoredItemRepository(session).get_active_keys(datetime.now(UTC))
