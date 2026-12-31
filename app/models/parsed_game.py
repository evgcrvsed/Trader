from datetime import datetime

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class ParsedGame(Base):
    """Игры, которые собирает парсер, и докуда он дошёл."""

    __tablename__ = 'parsed_games'

    app_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    title: Mapped[str] = mapped_column(Text, server_default='')
    total: Mapped[int] = mapped_column(server_default='0')  # сколько предметов у игры на маркете
    next_start: Mapped[int] = mapped_column(server_default='0')  # с какого предмета продолжать
    parsed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # None — собрана ещё не вся
