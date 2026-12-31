from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class IgnoredItem(Base):
    """Предметы, которые продавец больше не выставляет."""

    __tablename__ = 'ignored_items'

    id: Mapped[int] = mapped_column(primary_key=True)
    market_hash_name: Mapped[str] = mapped_column(Text, unique=True)
