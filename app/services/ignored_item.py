from datetime import UTC, datetime, timedelta

from db.session import get_db
from repositories.ignored_item import IgnoredItemRepository
from schemas.ignored_item import IgnoredItemRead


class IgnoredItemService:
    def ignore(self, market_hash_name: str, price: int, days: int) -> None:
        """Не трогать предмет несколько дней: сейчас он слишком дёшев, но цена может вырасти."""
        with get_db() as session:
            IgnoredItemRepository(session).save(market_hash_name, price, datetime.now(UTC) + timedelta(days=days))

    def get_active(self) -> list[IgnoredItemRead]:
        with get_db() as session:
            items = IgnoredItemRepository(session).get_active(datetime.now(UTC))
            return [IgnoredItemRead.model_validate(item) for item in items]

    def get_active_names(self) -> set[str]:
        with get_db() as session:
            return IgnoredItemRepository(session).get_active_names(datetime.now(UTC))
