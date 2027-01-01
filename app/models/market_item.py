from datetime import datetime

from sqlalchemy import DateTime, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class MarketItem(Base):
    """Предметы игр, собранные парсером. Их цены лежат в prices."""

    __tablename__ = 'market_items'

    app_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(Text, primary_key=True)
    title: Mapped[str] = mapped_column(Text, server_default='')
    kind: Mapped[str] = mapped_column(Text, server_default='')
    icon: Mapped[str] = mapped_column(Text, server_default='')

    # Что известно о продажах, подробности в domain/sales.py
    sold: Mapped[int | None]
    usual_price: Mapped[int | None]
    cheap_price: Mapped[int | None]
    low_price: Mapped[int | None]
    sold_year: Mapped[int | None]
    year_price: Mapped[int | None]
    history: Mapped[list | None] = mapped_column(JSONB, deferred=True)  # за год: [время, цена, сколько купили]

    # Проверка на прошлом, подробности в domain/replay.py
    trades: Mapped[int | None]
    trades_profit: Mapped[int | None]
    sold_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
