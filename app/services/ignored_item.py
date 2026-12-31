from db.session import get_db
from models import IgnoredItem
from repositories.ignored_item import IgnoredItemRepository
from schemas.ignored_item import IgnoredItemCreate, IgnoredItemRead


class IgnoredItemService:
    def create(self, data: IgnoredItemCreate) -> IgnoredItemRead:
        """Добавляет предмет в игнор. Если он там уже есть — возвращает существующий."""
        with get_db() as session:
            repo = IgnoredItemRepository(session)
            item = repo.get_by_market_hash_name(data.market_hash_name)
            if item is None:
                item = repo.add(IgnoredItem(**data.model_dump()))
            return IgnoredItemRead.model_validate(item)

    def get_by_market_hash_name(self, market_hash_name: str) -> IgnoredItemRead | None:
        with get_db() as session:
            item = IgnoredItemRepository(session).get_by_market_hash_name(market_hash_name)
            return IgnoredItemRead.model_validate(item) if item else None
