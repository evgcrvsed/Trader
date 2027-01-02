from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, false, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class Courier(Base):
    """Необычные курьеры Dota 2."""

    __tablename__ = 'couriers'

    name: Mapped[str] = mapped_column(Text, primary_key=True)
    icon: Mapped[str] = mapped_column(Text, server_default='')
    listed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))  # когда видели его в поиске
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # когда читали его лоты
    has_gems: Mapped[bool | None]  # у гривилей гемов не бывает


class CourierLot(Base):
    """Чужие лоты курьеров. Гемы у каждого экземпляра свои."""

    __tablename__ = 'courier_lots'

    listing_id: Mapped[str] = mapped_column(String(30), primary_key=True)
    courier: Mapped[str] = mapped_column(ForeignKey('couriers.name', ondelete='CASCADE'), index=True)
    price: Mapped[int]
    fee: Mapped[int] = mapped_column(server_default='0')  # какая часть цены — комиссия
    gems: Mapped[list[str]] = mapped_column(JSONB)  # «Prismatic: Dredge Earth»
    found_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    is_announced: Mapped[bool] = mapped_column(server_default=false())  # о выгодном лоте уже написали


class CourierPurchase(Base):
    """Курьеры, которых бот купил ради гемов."""

    __tablename__ = 'courier_purchases'

    listing_id: Mapped[str] = mapped_column(String(30), primary_key=True)
    courier: Mapped[str] = mapped_column(Text)
    icon: Mapped[str] = mapped_column(Text, server_default='')
    price: Mapped[int]
    gems: Mapped[list[str]] = mapped_column(JSONB)
    bought_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
