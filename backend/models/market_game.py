from datetime import datetime

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class MarketGame(Base):
    """Игры, у которых есть предметы на маркете: из них владелец выбирает, что собирать парсеру."""

    __tablename__ = 'market_games'

    app_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    items: Mapped[int | None]  # сколько в ней разных предметов. Пусто — не узнавали
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
