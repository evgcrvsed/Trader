from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class ParsedGame(Base):
    """Игры, по которым ссылки на предметы уже собраны."""

    __tablename__ = 'parsed_games'

    app_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    parsed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ParsedItem(Base):
    """Собранные ссылки на предметы маркета."""

    __tablename__ = 'parsed_items'

    id: Mapped[int] = mapped_column(primary_key=True)
    app_id: Mapped[str] = mapped_column(ForeignKey('parsed_games.app_id', ondelete='CASCADE'), index=True)
    url: Mapped[str] = mapped_column(Text, unique=True)
