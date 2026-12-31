from typing import Generic, TypeVar

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

T = TypeVar('T')


class BaseRepository(Generic[T]):
    def __init__(self, session: Session, model: type[T]):
        self.session = session
        self.model = model

    def add(self, obj: T) -> T:
        self.session.add(obj)
        return obj

    def add_missing(self, rows: list[dict]) -> None:
        """Добавляет строки, пропуская те, что уже есть в базе."""
        if rows:
            self.session.execute(insert(self.model).on_conflict_do_nothing(), rows)

    def get_by_id(self, id_: int | str | tuple) -> T | None:
        return self.session.get(self.model, id_)

    def get_all(self) -> list[T]:
        return list(self.session.scalars(select(self.model)).all())

    def delete(self, obj: T) -> None:
        self.session.delete(obj)
