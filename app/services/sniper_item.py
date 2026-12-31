from db.session import get_db
from repositories.sniper_item import SniperItemRepository
from schemas.sniper_item import SniperItemCreate, SniperItemRead


class SniperItemService:
    def get_queue(self) -> list[SniperItemRead]:
        """Предметы, за которыми следит снайпер, в порядке обхода."""
        with get_db() as session:
            return [SniperItemRead.model_validate(item) for item in SniperItemRepository(session).get_queue()]

    def save(self, item: SniperItemRead) -> None:
        with get_db() as session:
            SniperItemRepository(session).update(item.id, item.model_dump(exclude={'id'}))

    def move_to_trash(self, item: SniperItemRead) -> None:
        item.in_trash = True
        self.save(item)

    def add(self, items: list[SniperItemCreate]) -> int:
        """Ставит предметы в конец очереди и возвращает, сколько из них новых."""
        with get_db() as session:
            repo = SniperItemRepository(session)
            before = repo.count()
            repo.add_missing([item.model_dump() for item in items])
            return repo.count() - before
