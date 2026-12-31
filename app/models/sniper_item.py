from datetime import datetime

from sqlalchemy import BigInteger, DateTime, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class SniperItem(Base):
    """Предметы, за которыми следит снайпер. Цены в копейках."""

    __tablename__ = 'sniper_items'
    __table_args__ = (UniqueConstraint('game_id', 'name'),)

    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(Text, unique=True)
    game_id: Mapped[str] = mapped_column(String(20))
    context_id: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(Text)
    item_name: Mapped[str | None] = mapped_column(Text)
    item_nameid: Mapped[int | None] = mapped_column(BigInteger)

    # Наша заявка на покупку
    status: Mapped[str] = mapped_column(String(20), index=True)
    buy_order: Mapped[int]
    buy_order_id: Mapped[str] = mapped_column(String(30))

    # Последние цены с маркета
    market_buy: Mapped[int | None]
    market_sell: Mapped[int | None]
    kf: Mapped[float | None]
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
