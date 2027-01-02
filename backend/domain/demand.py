"""Насколько быстро предмет купят."""

from enum import StrEnum

from schemas.lot import LotRead

MANY_ORDERS = 1000  # при такой очереди покупают и по цене заметно выше заявок
HOT_SHARE = 0.75
COLD_SHARE = 0.40

BUSY_SALES = 60  # чаще двух раз в день: цены покупки и продажи уже сошлись, перепродавать не на чем
HOT_SALES = 30  # в месяц, то есть хотя бы раз в день
WARM_SALES = 4  # хотя бы раз в неделю: на таких владелец зарабатывал больше, чем на горячих


class Demand(StrEnum):
    HOT = 'hot'
    WARM = 'warm'
    COLD = 'cold'


def get_demand_by_sales(sold: int) -> Demand:
    """По числу продаж за месяц."""
    if sold >= HOT_SALES:
        return Demand.HOT
    return Demand.WARM if sold >= WARM_SALES else Demand.COLD


def get_demand(price: int, best_order: int, orders_count: int) -> Demand:
    """По заявкам на покупку: сколько их и как близко они к нашей цене."""
    share = best_order / price
    if share >= HOT_SHARE or orders_count >= MANY_ORDERS:
        return Demand.HOT
    return Demand.WARM if share >= COLD_SHARE else Demand.COLD


def get_lot_demand(lot: LotRead) -> Demand | None:
    """Спрос на то, что стоит на продаже. None — заявок на такой предмет ещё не смотрели."""
    return None if lot.best_order is None else get_demand(lot.price, lot.best_order, lot.orders_count or 0)
