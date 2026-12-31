from datetime import datetime
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict

from domain.links import get_game_id, get_item_name
from schemas.market_url import MarketUrl
from steam.models import GameOptions

NO_ORDER = '0'


class ItemStatus(StrEnum):
    IDLE = 'IDLE'  # заявки нет
    LISTING = 'LISTING'  # заявка на покупку выставлена
    AFK = 'AFK'  # не подошёл, на следующем проходе уедет в трэш


class SniperItemCreate(BaseModel):
    url: MarketUrl
    game_id: str
    context_id: str
    item_name: str | None = None
    item_nameid: int | None = None
    status: ItemStatus = ItemStatus.IDLE
    in_trash: bool = False
    buy_order: int = 0
    buy_order_id: str = NO_ORDER
    market_buy: int | None = None
    market_sell: int | None = None
    kf: float | None = None

    @classmethod
    def from_url(cls, url: str) -> Self:
        game = GameOptions.by_app_id(get_game_id(url))
        return cls(url=url, game_id=game.app_id, context_id=game.context_id)


class SniperItemRead(SniperItemCreate):
    model_config = ConfigDict(from_attributes=True, validate_assignment=True)

    id: int
    checked_at: datetime | None = None

    @property
    def name(self) -> str:
        return get_item_name(self.url)
