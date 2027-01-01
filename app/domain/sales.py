"""Что говорит о предмете история его продаж."""

from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import NamedTuple

from steam.schemas import SalePoint

YEAR = timedelta(days=365)
MONTH = timedelta(days=30)
WEEK = timedelta(days=7)
MIN_FILLS = 2  # хотя бы столько раз за месяц предмет должны отдать, иначе заявку можно ждать вечно


class Sales(NamedTuple):
    sold: int = 0  # сколько раз купили за месяц
    usual_price: int | None = None  # половина покупок за месяц была не дешевле
    cheap_price: int | None = None  # за столько его и правда отдают: каждая десятая покупка, но не меньше двух за месяц
    low_price: int | None = None  # до стольких может подешеветь: обычная цена за год или за неделю, какая ниже
    sold_year: int = 0  # сколько раз купили за год
    year_price: int | None = None  # половина покупок за год была не дешевле


def summarize(points: Iterable[SalePoint], now: datetime) -> Sales:
    """В истории видно, сколько платил покупатель. Самые дешёвые покупки — это заявки, в которые кто-то продал сразу."""
    year = [point for point in points if point.time >= now - YEAR]
    if not year:
        return Sales()
    of_year = {'sold_year': sum(point.count for point in year), 'year_price': get_usual_price(year)}
    month = [point for point in year if point.time >= now - MONTH]
    if not month:
        return Sales(**of_year)
    week = [point for point in month if point.time >= now - WEEK]
    sold = sum(point.count for point in month)
    return Sales(
        sold=sold,
        usual_price=get_usual_price(month),
        cheap_price=get_price_at(month, count_cheap(sold)),
        low_price=min(get_usual_price(points) for points in (year, week) if points),
        **of_year,
    )


def count_cheap(sold: int) -> float:
    """Сколько раз за месяц предмет отдают по дешёвой цене."""
    return max(MIN_FILLS, sold / 10)


def get_usual_price(points: list[SalePoint]) -> int:
    return get_price_at(points, sum(point.count for point in points) / 2)


def get_price_at(points: list[SalePoint], place: float) -> int:
    """Цена покупки, которая стоит на этом месте, если считать от самой дешёвой."""
    points = sorted(points, key=lambda point: point.price)
    for point in points:
        place -= point.count
        if place <= 0:
            return point.price
    return points[-1].price
