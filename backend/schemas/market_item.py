from datetime import datetime
from typing import NamedTuple

from pydantic import BaseModel, ConfigDict


class ItemKey(NamedTuple):
    """Одинаковые названия бывают в разных играх."""

    app_id: str
    name: str


class ParsedGameRead(BaseModel):
    """Игра в очереди парсера."""

    model_config = ConfigDict(from_attributes=True)

    app_id: str
    title: str = ''
    first: int = 0  # с какого места поиска начинаем
    total: int = 0  # сколько предметов оттуда смотрим
    next_start: int = 0
    parsed_at: datetime | None = None


class MarketGameRead(BaseModel):
    """Игра, у которой есть предметы на маркете."""

    model_config = ConfigDict(from_attributes=True)

    app_id: str
    title: str
    items: int | None = None  # сколько в ней разных предметов


class MarketItemRead(BaseModel):
    """Предмет вместе с последней ценой. Цены в копейках, как их платит покупатель."""

    model_config = ConfigDict(from_attributes=True)

    app_id: str
    name: str
    title: str
    kind: str
    icon: str
    sold: int | None
    usual_price: int | None
    sold_year: int | None
    year_price: int | None
    week_price: int | None = None
    trades: int | None
    trades_profit: int | None
    buy_order: int = 0
    sell_order: int = 0
    orders_count: int = 0
    sellers_count: int = 0
    checked_at: datetime | None = None  # когда узнали цену
    is_rough: bool = False  # цена примерная: перед заявкой аккаунт узнаёт точную
    sold_checked_at: datetime | None = None  # когда узнали продажи

    @property
    def key(self) -> ItemKey:
        return ItemKey(self.app_id, self.name)
