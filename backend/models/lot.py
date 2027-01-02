from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class Lot(Base):
    """Наши лоты для кабинета. Настоящий список хранит Steam, с ним сверяемся в начале каждого круга."""

    __tablename__ = 'lots'

    listing_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey('accounts.id', ondelete='CASCADE'), index=True)
    app_id: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(Text)

    title: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    details: Mapped[str] = mapped_column(Text)
    icon: Mapped[str] = mapped_column(Text)

    price: Mapped[int]  # заплатит покупатель
    seller_price: Mapped[int]  # получим мы
    is_waiting: Mapped[bool]  # ждёт подтверждения в Steam Guard
    listed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
