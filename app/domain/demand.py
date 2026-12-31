"""Насколько быстро предмет купят. Судим по заявкам на покупку: сколько их и как близко они к нашей цене."""

from enum import StrEnum

MANY_ORDERS = 1000  # при такой очереди покупают и по цене заметно выше заявок
HOT_SHARE = 0.75
COLD_SHARE = 0.40


class Demand(StrEnum):
    HOT = 'горячий'
    WARM = 'средний'
    COLD = 'холодный'


def get_demand(price: int, best_order: int, orders_count: int) -> Demand:
    share = best_order / price
    if share >= HOT_SHARE or orders_count >= MANY_ORDERS:
        return Demand.HOT
    return Demand.WARM if share >= COLD_SHARE else Demand.COLD
