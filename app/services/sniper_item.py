from datetime import UTC, datetime, timedelta

from db.session import get_db
from models import SniperItem
from repositories.sniper_item import SniperItemRepository
from schemas.sniper_item import SniperItemCreate, SniperItemRead

CANDIDATE_RECHECK = timedelta(hours=6)


class SniperItemService:
    def get_with_orders(self) -> list[SniperItemRead]:
        with get_db() as session:
            return to_schemas(SniperItemRepository(session).get_with_orders())

    def get_orders_to_check(self, limit: int, recheck_minutes: int) -> list[SniperItemRead]:
        with get_db() as session:
            before = datetime.now(UTC) - timedelta(minutes=recheck_minutes)
            return to_schemas(SniperItemRepository(session).get_orders_to_check(limit, before))

    def get_candidates(self, limit: int) -> list[SniperItemRead]:
        with get_db() as session:
            before = datetime.now(UTC) - CANDIDATE_RECHECK
            return to_schemas(SniperItemRepository(session).get_candidates(limit, before))

    def get_by_names(self, keys: list[tuple[str, str]]) -> list[SniperItemRead]:
        with get_db() as session:
            return to_schemas(SniperItemRepository(session).get_by_names(keys))

    def get_game_ids(self) -> list[str]:
        with get_db() as session:
            return SniperItemRepository(session).get_game_ids()

    def save(self, item: SniperItemRead) -> None:
        with get_db() as session:
            SniperItemRepository(session).update(item.id, item.model_dump(exclude={'id'}))

    def touch(self, item: SniperItemRead) -> None:
        """Сохраняет предмет и отмечает, что его только что проверили."""
        item.checked_at = datetime.now(UTC)
        self.save(item)

    def add(self, items: list[SniperItemCreate]) -> int:
        """Добавляет предметы и возвращает, сколько из них новых."""
        with get_db() as session:
            repo = SniperItemRepository(session)
            before = repo.count()
            repo.add_missing([item.model_dump() for item in items])
            return repo.count() - before


def to_schemas(rows: list[SniperItem]) -> list[SniperItemRead]:
    return [SniperItemRead.model_validate(row) for row in rows]
