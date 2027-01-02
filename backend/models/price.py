from datetime import datetime

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class Price(Base):
    """Последние известные цены предметов, в копейках. Пока цена свежая, бот не спрашивает о ней Steam."""

    __tablename__ = 'prices'

    app_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(Text, primary_key=True)
    buy_order: Mapped[int]
    sell_order: Mapped[int]
    currency: Mapped[int]
    orders_count: Mapped[int]
    sellers_count: Mapped[int]
    is_rough: Mapped[bool] = mapped_column(server_default='false')  # гость прочитал её в чужой валюте, точна до десятков копеек
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
