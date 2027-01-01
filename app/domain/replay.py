"""Проверка на прошлом: сколько предмет принёс бы за год, если торговать им по нашим правилам."""

from collections import deque
from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import NamedTuple

from domain.pricing import get_seller_price
from domain.sales import MONTH, YEAR, count_cheap, get_price_at, get_usual_price
from steam.schemas import SalePoint, WalletInfo

MIN_SOLD = 8  # за месяц: по редким покупкам цену не угадать
MIN_MARGIN = 0.2


class Replay(NamedTuple):
    trades: int = 0
    profit: int = 0


def replay(points: Iterable[SalePoint], now: datetime, hold: timedelta, wallet: WalletInfo) -> Replay:
    """Весь год держим одну штуку: либо заявку по дешёвой цене, либо лот по обычной.

    Заявка сработала, если кто-то отдал предмет не дороже неё, а лот — если кто-то заплатил не меньше.
    Обе цены считаем по предыдущему месяцу, в будущее не подглядываем.
    """
    month: deque[SalePoint] = deque()
    bought_at, cost = None, 0
    order = usual = income = 0
    today = None
    trades = profit = 0
    for point in points:
        if point.time < now - YEAR:
            continue
        if point.time.date() != today:  # цены пересматриваем раз в день
            today = point.time.date()
            while month and month[0].time < point.time - MONTH:
                month.popleft()
            sold = sum(past.count for past in month)
            order = usual = income = 0
            if sold >= MIN_SOLD:
                order, usual = get_price_at(list(month), count_cheap(sold)), get_usual_price(list(month))
                income = get_seller_price(usual, wallet)
        month.append(point)
        if not usual:
            continue
        if bought_at is None:
            if income >= order * (1 + MIN_MARGIN) and point.price <= order:
                bought_at, cost = point.time, order
        elif point.time >= bought_at + hold and point.price >= usual:
            trades, profit = trades + 1, profit + income - cost
            bought_at = None
    return Replay(trades, profit)
