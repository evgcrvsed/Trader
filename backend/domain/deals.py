"""Сводит покупки и продажи одинаковых предметов в сделки."""

from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import NamedTuple

from domain.demand import Demand, get_lot_demand
from schemas.lot import LotRead
from schemas.market_item import ItemKey
from steam.models import GameOptions


class Event(NamedTuple):
    """Продажа или покупка из истории маркета."""

    id: int
    account_id: int
    app_id: str
    name: str
    is_sale: bool
    money: int
    made_at: datetime
    hold_days: int | None = None  # столько дней после покупки его нельзя продать

    @property
    def key(self) -> ItemKey:
        return ItemKey(self.app_id, self.name)


@dataclass
class Forecast:
    """Чего ждать от купленного, которое ещё не выставлено, по нынешним ценам."""

    price: int  # за сколько его выставим
    income: int  # сколько придёт
    demand: Demand


@dataclass
class Trade:
    """Предмет целиком: за сколько купили и сколько за него получили. Одной из половин может не быть."""

    purchase: Event | None = None
    sale: Event | None = None
    lot: LotRead | None = None  # купленный предмет, который сейчас продаётся
    forecast: Forecast | None = None  # если ещё не продаётся

    @property
    def last(self) -> Event:
        return self.sale or self.purchase

    @property
    def profit(self) -> int | None:
        return self.sale.money - self.purchase.money if self.sale and self.purchase else None

    @property
    def expected_profit(self) -> int | None:
        """Сколько заработаем, если лот купят прямо сейчас, а ещё не выставленное — по нынешней цене."""
        if self.lot:
            return self.lot.seller_price - self.purchase.money
        return self.forecast.income - self.purchase.money if self.forecast else None

    @property
    def demand(self) -> Demand | None:
        """Насколько быстро купят то, что мы перепродаём."""
        if self.lot:
            return get_lot_demand(self.lot)
        return self.forecast.demand if self.forecast else None

    @property
    def sellable_at(self) -> datetime:
        """С какого времени Steam разрешает продать купленное. Дни он считает с полуночи по Гринвичу."""
        bought_at = self.purchase.made_at.astimezone(UTC)
        hold = self.purchase.hold_days
        days = GameOptions.get_hold_days(self.purchase.app_id) if hold is None else hold
        return datetime.combine(bought_at.date(), time(), UTC) + timedelta(days=days) if days else bought_at


def match(events: Iterable[Event]) -> list[Trade]:
    """Продажа закрывает самую раннюю непроданную покупку такого же предмета. События — от старых к новым."""
    trades: list[Trade] = []
    unsold: dict[tuple, deque[Trade]] = defaultdict(deque)
    for event in events:
        waiting = unsold[event.account_id, event.app_id, event.name]
        if event.is_sale and waiting:
            waiting.popleft().sale = event
            continue
        trade = Trade(sale=event) if event.is_sale else Trade(purchase=event)
        trades.append(trade)
        if not event.is_sale:
            waiting.append(trade)
    return trades


def attach_lots(trades: Iterable[Trade], lots: Iterable[LotRead]) -> None:
    """Находит у непроданных покупок их лоты. Раньше купленное считаем проданным раньше. Сделки — от новых к старым."""
    offered: dict[tuple, list[LotRead]] = defaultdict(list)
    for lot in lots:
        offered[lot.account_id, lot.app_id, lot.name].append(lot)
    for trade in reversed(list(trades)):
        if trade.sale is None and (same := offered[trade.purchase.account_id, trade.purchase.app_id, trade.purchase.name]):
            trade.lot = same.pop(0)


def count_unsold(trades: Iterable[Trade]) -> int:
    """Сколько денег лежит в купленном, но ещё не проданном."""
    return sum(trade.purchase.money for trade in trades if trade.purchase and trade.sale is None)
