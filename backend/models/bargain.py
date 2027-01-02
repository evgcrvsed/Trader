from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class CardOffer(Base):
    """Игры и наборы с карточками, которые сейчас продают со скидкой."""

    __tablename__ = 'card_offers'

    id: Mapped[str] = mapped_column(Text, primary_key=True)  # как в адресе магазина: app/357070 или sub/66335
    name: Mapped[str] = mapped_column(Text)
    image: Mapped[str] = mapped_column(Text, server_default='')
    price: Mapped[int]
    discount: Mapped[int]
    app_ids: Mapped[list[str]] = mapped_column(ARRAY(Text))  # в наборе игр несколько
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))  # когда видели его на распродаже
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # до какого времени скидка
    package_id: Mapped[int | None]  # по этому номеру её кладут в корзину


class OfferPrice(Base):
    """Как менялась цена игры: строка появляется, когда бот увидел новую цену."""

    __tablename__ = 'offer_prices'

    offer_id: Mapped[str] = mapped_column(Text, primary_key=True)
    since: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    price: Mapped[int]
    discount: Mapped[int]  # 0 — скидка кончилась


class CardSet(Base):
    """Карточки одной игры и почём их продают. Пусто — на маркете таких нет."""

    __tablename__ = 'card_sets'

    app_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    cards: Mapped[list[dict]] = mapped_column(JSONB, deferred=True)
    size: Mapped[int]  # сколько карточек в наборе
    income: Mapped[int]  # сколько придёт за те, что выпадут, если продать по цене самых дешёвых лотов
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CardAverage(Base):
    """Примерно то же самое, но сразу для всех игр распродажи: с сайта steam.tools."""

    __tablename__ = 'card_averages'

    app_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    size: Mapped[int]
    income: Mapped[int]


class OwnedGame(Base):
    """Игры, которые на аккаунте уже есть: второй раз их не купить."""

    __tablename__ = 'owned_games'

    account_id: Mapped[int] = mapped_column(ForeignKey('accounts.id', ondelete='CASCADE'), primary_key=True)
    app_id: Mapped[str] = mapped_column(String(10), primary_key=True)


class GamePurchase(Base):
    """Игры, которые купили ради карточек."""

    __tablename__ = 'game_purchases'

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey('accounts.id', ondelete='CASCADE'))
    offer_id: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    image: Mapped[str] = mapped_column(Text)
    app_ids: Mapped[list[str]] = mapped_column(ARRAY(Text))  # только те, которых до покупки не было
    price: Mapped[int]
    bought_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_auto: Mapped[bool]  # бот купил сам, а не по кнопке владельца
    is_paid: Mapped[bool]  # False — оплату отправили, а Steam не сказал, прошла ли она
