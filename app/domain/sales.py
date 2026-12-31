"""Что говорит о предмете история его продаж."""

from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import NamedTuple

from steam.schemas import SalePoint

MONTH = timedelta(days=30)
WEEK = timedelta(days=7)


class Sales(NamedTuple):
    sold: int = 0  # сколько раз купили за месяц
    usual_price: int | None = None  # половина покупок была не дешевле
    low_price: int | None = None  # осторожная цена: не дешевле неё были три покупки из четырёх


def summarize(points: Iterable[SalePoint], now: datetime) -> Sales:
    """Купленное обычно можно продать только через неделю, поэтому важно, насколько предмет дешевеет."""
    month = [point for point in points if point.time >= now - MONTH]
    if not month:
        return Sales()
    low_price = get_price_at(month, 0.25)
    if week := [point for point in month if point.time >= now - WEEK]:
        low_price = min(low_price, get_price_at(week, 0.5))  # предмет дешевеет: верим последней неделе
    return Sales(sum(point.count for point in month), get_price_at(month, 0.5), low_price)


def get_price_at(points: list[SalePoint], share: float) -> int:
    """Цена, дешевле которой была только указанная доля покупок."""
    points = sorted(points, key=lambda point: point.price)
    left = sum(point.count for point in points) * share
    for point in points:
        left -= point.count
        if left <= 0:
            return point.price
    return points[-1].price
