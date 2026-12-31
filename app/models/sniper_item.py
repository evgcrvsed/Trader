from datetime import datetime

from sqlalchemy import BigInteger, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class SniperItem(Base):
    """Очередь снайпера и его трэш. Предметы обходятся в порядке id, цены в копейках."""

    __tablename__ = 'sniper_items'

    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(Text, unique=True)
    game_id: Mapped[str] = mapped_column(String(20))
    context_id: Mapped[str] = mapped_column(String(20))
    item_name: Mapped[str | None] = mapped_column(Text)
    item_nameid: Mapped[int | None] = mapped_column(BigInteger)

    status: Mapped[str] = mapped_column(String(20))
    in_trash: Mapped[bool] = mapped_column(index=True)

    # Наша заявка на покупку
    buy_order: Mapped[int]
    buy_order_id: Mapped[str] = mapped_column(String(30))

    # Последние цены с маркета
    market_buy: Mapped[int | None]
    market_sell: Mapped[int | None]
    kf: Mapped[float | None]
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
