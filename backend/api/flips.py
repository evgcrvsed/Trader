"""Строка «купить и перепродать»: такие показывают и «Закупка», и «Парсер цен»."""

from datetime import datetime
from typing import Self

from pydantic import BaseModel

from api.common import ItemView
from domain.demand import Demand
from domain.flips import Flip
from domain.sales import get_fair_price
from steam.models import GameOptions

SORTS = {
    'year': lambda flip: flip.item.trades_profit or 0,
    'margin': lambda flip: flip.margin,
    'profit': lambda flip: flip.profit,
    'sold': lambda flip: flip.item.sold or 0,
    'price': lambda flip: flip.cost,
}


class FlipView(BaseModel):
    item: ItemView
    cost: int  # наша заявка
    sale_price: int
    income: int
    profit: int
    margin: float
    is_first: bool
    best_order: int
    cheapest_lot: int
    usual_price: int | None  # за сколько его обычно покупают
    hold_days: int  # столько дней после покупки его нельзя продать
    orders_count: int
    sellers_count: int
    trades: int | None
    trades_profit: int | None
    sold: int | None
    demand: Demand
    placed_at: datetime | None

    @classmethod
    def of(cls, flip: Flip, placed_at: datetime | None = None) -> Self:
        item = flip.item
        return cls(
            item=ItemView.of(item.app_id, item.name, item.title, item.kind, item.icon),
            cost=flip.cost, sale_price=flip.sale_price, income=flip.income, profit=flip.profit, margin=round(flip.margin, 1),
            is_first=flip.is_first or placed_at is not None and item.buy_order == flip.cost,  # лучшая заявка и есть наша
            best_order=item.buy_order, cheapest_lot=item.sell_order,
            usual_price=get_fair_price(item.usual_price, item.year_price, item.week_price),
            hold_days=GameOptions.get_hold_days(item.app_id),
            orders_count=item.orders_count, sellers_count=item.sellers_count,
            trades=item.trades, trades_profit=item.trades_profit, sold=item.sold, demand=flip.demand, placed_at=placed_at,
        )


def find(flips: list[Flip], text: str) -> list[Flip]:
    text = text.strip().lower()
    return [flip for flip in flips if text in f'{flip.item.title} {flip.item.name} {flip.item.kind}'.lower()]
