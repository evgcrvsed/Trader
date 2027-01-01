"""Проверка на прошлом: сколько предмет принёс бы за год, если держать заявку на нынешнем уровне."""

from datetime import datetime, timedelta
from typing import NamedTuple

from domain.pricing import get_seller_price
from domain.sales import MONTH, YEAR, get_fair_price, get_usual_price
from steam.schemas import SalePoint, WalletInfo

PATIENCE = timedelta(days=60)  # если лот столько не покупают, ставим цену, которая стала обычной


class Replay(NamedTuple):
    trades: int = 0
    profit: int = 0


def replay(points: list[SalePoint], now: datetime, hold: timedelta, share: float, wallet: WalletInfo) -> Replay:
    """Весь год держим одну штуку: либо заявку на такой доле обычной цены, либо лот по обычной.

    Заявка сработала, если кто-то отдал предмет не дороже неё, а лот — если кто-то заплатил не меньше.
    Обычную цену на каждый день считаем по прошлому, в будущее не подглядываем.
    """
    points = [point for point in points if point.time >= now - YEAR]
    usual = today = bought_at = None
    cost = price = trades = profit = 0
    for number, point in enumerate(points):
        if point.time.date() != today:  # цены пересматриваем раз в день
            today = point.time.date()
            month = [past for past in points[:number] if past.time >= point.time - MONTH]
            usual = get_fair_price(get_usual_price(month), get_usual_price(points[:number])) if month else None
        if usual is None or point.time < points[0].time + MONTH:  # судить ещё не по чему
            continue
        if bought_at is None:
            order = int(usual * share)
            if max(point.price, wallet.lowest_price) <= order:
                bought_at, cost, price = point.time, order, usual
        elif point.time >= bought_at + hold:
            if point.time >= bought_at + PATIENCE:
                price = usual
            if point.price >= price:
                trades, profit = trades + 1, profit + get_seller_price(price, wallet) - cost
                bought_at = None
    if bought_at and usual:  # не продали — считаем по нынешней цене, если это убыток
        profit += min(0, get_seller_price(usual, wallet) - cost)
    return Replay(trades, profit)
