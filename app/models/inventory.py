from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class Inventory(Base):
    """Инвентарь одной игры, каким его последний раз отдал Steam. Выставленные предметы бот убирает сам."""

    __tablename__ = 'inventories'

    account_id: Mapped[int] = mapped_column(ForeignKey('accounts.id', ondelete='CASCADE'), primary_key=True)
    app_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    items: Mapped[dict] = mapped_column(JSONB)  # номер предмета -> предмет
    loaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
