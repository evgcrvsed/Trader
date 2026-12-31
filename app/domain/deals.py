"""Сводит покупки и продажи одинаковых предметов в сделки."""

from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import NamedTuple


class Event(NamedTuple):
    """Продажа или покупка из истории маркета."""

    id: int
    account_id: int
    app_id: str
    name: str
    is_sale: bool
    money: int
    made_at: datetime


@dataclass
class Trade:
    """Предмет целиком: за сколько купили и сколько за него получили. Одной из половин может не быть."""

    purchase: Event | None = None
    sale: Event | None = None

    @property
    def last(self) -> Event:
        return self.sale or self.purchase

    @property
    def profit(self) -> int | None:
        return self.sale.money - self.purchase.money if self.sale and self.purchase else None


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
