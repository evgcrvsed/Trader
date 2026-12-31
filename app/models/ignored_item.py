from datetime import datetime

from sqlalchemy import DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class IgnoredItem(Base):
    """Предметы, которые пока слишком дёшевы для продажи. После until цену проверяем снова."""

    __tablename__ = 'ignored_items'

    id: Mapped[int] = mapped_column(primary_key=True)
    market_hash_name: Mapped[str] = mapped_column(Text, unique=True)
    app_id: Mapped[str] = mapped_column(Text, server_default='')
    title: Mapped[str] = mapped_column(Text, server_default='')
    kind: Mapped[str] = mapped_column(Text, server_default='')
    icon: Mapped[str] = mapped_column(Text, server_default='')
    price: Mapped[int | None]
    until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
