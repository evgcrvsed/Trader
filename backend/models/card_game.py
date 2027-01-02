from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class CardGame(Base):
    """Игры, в которых выпадают карточки Steam. Выбитые до конца остаются: по ним видно, сколько бот уже добыл."""

    __tablename__ = 'card_games'

    account_id: Mapped[int] = mapped_column(ForeignKey('accounts.id', ondelete='CASCADE'), primary_key=True)
    app_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    image: Mapped[str | None] = mapped_column(Text)  # превью из магазина. None — ещё не спрашивали, пусто — его нет
    drops_left: Mapped[int]  # сколько карточек ещё выпадет
    dropped: Mapped[int] = mapped_column(server_default='0')  # сколько выпало при боте
    dropped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # и когда последняя
    hours: Mapped[float]  # сколько часов наиграно
    refund_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # до этого времени игру можно вернуть
    skip_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # карточки не падают, пока отложили
    is_allowed: Mapped[bool | None]  # что решил владелец. Пусто — решает бот
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
