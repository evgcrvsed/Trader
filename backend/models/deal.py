from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class Deal(Base):
    """Продажи и покупки из истории маркета."""

    __tablename__ = 'deals'
    __table_args__ = (UniqueConstraint('account_id', 'listing_id', 'is_sale', 'made_at'),)

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey('accounts.id', ondelete='CASCADE'))
    listing_id: Mapped[str] = mapped_column(String(20))
    is_sale: Mapped[bool]
    made_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    money: Mapped[int]  # сколько получили за продажу или заплатили за покупку, комиссии учтены

    app_id: Mapped[str] = mapped_column(String(10))
    context_id: Mapped[str] = mapped_column(String(20), server_default='')  # в каком инвентаре игры предмет. У старых сделок пусто
    hold_days: Mapped[int | None]  # столько дней после покупки Steam не даёт предмет продать. У старых сделок пусто
    name: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    icon: Mapped[str] = mapped_column(Text)
