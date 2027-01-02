from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, false
from sqlalchemy.orm import Mapped, mapped_column

from core.crypto import EncryptedText
from models.base import Base


class Account(Base):
    """Аккаунты Steam. Пароли, секреты и cookies зашифрованы."""

    __tablename__ = 'accounts'

    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(Text, unique=True)
    steam_id: Mapped[str] = mapped_column(String(20))
    password: Mapped[str] = mapped_column(EncryptedText)
    shared_secret: Mapped[str] = mapped_column(EncryptedText)
    identity_secret: Mapped[str] = mapped_column(EncryptedText)

    # Свой прокси. auto_proxy: если он умер, взять другой рабочий из списка
    proxy_id: Mapped[int | None] = mapped_column(ForeignKey('proxies.id', ondelete='SET NULL'))
    auto_proxy: Mapped[bool]
    # Все прокси молчат: True — работать напрямую, False — остановиться
    direct_fallback: Mapped[bool] = mapped_column(server_default=false())

    # Нажат «Старт»: после перезапуска контейнера торговля продолжится сама
    is_trading: Mapped[bool] = mapped_column(server_default=false())

    # С какой страницы догружать старые сделки. None — история загружена целиком
    old_deals_page: Mapped[int | None] = mapped_column(server_default='2')

    # Последний успешный вход
    cookies: Mapped[str | None] = mapped_column(EncryptedText)
    client_token: Mapped[str | None] = mapped_column(EncryptedText)  # вход не на сайт, а туда, куда входит клиент Steam
    balance: Mapped[int | None]
    nickname: Mapped[str] = mapped_column(Text, server_default='')
    avatar: Mapped[str] = mapped_column(Text, server_default='')
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
