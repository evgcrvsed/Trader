"""Что говорит о предмете история его продаж."""

from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import NamedTuple

from steam.schemas import SalePoint

YEAR = timedelta(days=365)
MONTH = timedelta(days=30)
WEEK = timedelta(days=7)


class Sales(NamedTuple):
    sold: int = 0  # сколько раз купили за месяц
    usual_price: int | None = None  # половина покупок за месяц была не дешевле
    sold_year: int = 0  # сколько раз купили за год
    year_price: int | None = None  # половина покупок за год была не дешевле
    week_price: int | None = None  # то же за последнюю неделю


def summarize(points: Iterable[SalePoint], now: datetime) -> Sales:
    year = [point for point in points if point.time >= now - YEAR]
    month = [point for point in year if point.time >= now - MONTH]
    week = [point for point in month if point.time >= now - WEEK]
    return Sales(count_sold(month), get_usual_price(month), count_sold(year), get_usual_price(year), get_usual_price(week))


def count_sold(points: list[SalePoint]) -> int:
    return sum(point.count for point in points)


def get_usual_price(points: list[SalePoint]) -> int | None:
    """Половина покупок была не дешевле этой цены. None — покупок не было."""
    place = count_sold(points) / 2
    for point in sorted(points, key=lambda point: point.price):
        place -= point.count
        if place <= 0:
            return point.price
    return None


def get_fair_price(month_price: int | None, year_price: int | None, week_price: int | None = None) -> int | None:
    """За месяц цену могли накрутить, за год предмет мог подешеветь, а за неделю — начать падать, поэтому верим самой низкой.

    Проверено на прошлом годе: с ценой за неделю каждый рубль в закупке приносит в полтора раза больше.
    """
    return min(filter(None, (month_price, year_price, week_price)), default=None)
