from datetime import datetime

from sqlalchemy import DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column

from core.crypto import EncryptedText
from models.base import Base


class Proxy(Base):
    """Прокси и результат последней проверки. Адрес с логином и паролем зашифрован."""

    __tablename__ = 'proxies'

    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(EncryptedText)
    is_working: Mapped[bool | None]
    latency: Mapped[int | None]
    error: Mapped[str | None] = mapped_column(Text)
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    refused_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # Steam не дал страницу. Пусто — даёт
