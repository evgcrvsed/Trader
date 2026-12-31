import logging

from pydantic import ValidationError

from db.session import get_db
from models import ParsedGame
from repositories.parsed_game import ParsedGameRepository, ParsedItemRepository
from schemas.parsed_game import ParsedItemCreate

log = logging.getLogger('Сборщик')


class ParsedGameService:
    def is_parsed(self, app_id: str) -> bool:
        with get_db() as session:
            return ParsedGameRepository(session).get_by_id(app_id) is not None

    def save(self, app_id: str, urls: list[str]) -> None:
        items = []
        for url in urls:
            try:
                items.append(ParsedItemCreate(app_id=app_id, url=url).model_dump())
            except ValidationError:
                log.warning('Это не ссылка на предмет маркета, пропускаю: %s', url)
        with get_db() as session:
            ParsedGameRepository(session).add_missing([{'app_id': app_id}])
            ParsedItemRepository(session).add_missing(items)

    def get_urls(self, app_id: str) -> list[str]:
        with get_db() as session:
            return ParsedItemRepository(session).get_urls(app_id)

    def forget(self, app_id: str) -> bool:
        """Удаляет собранные ссылки, чтобы сборщик прошёл игру заново."""
        with get_db() as session:
            repo = ParsedGameRepository(session)
            game: ParsedGame | None = repo.get_by_id(app_id)
            if game is None:
                return False
            repo.delete(game)
            return True
