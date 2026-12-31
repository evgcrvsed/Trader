"""Правила отбора: какие предметы снайперу не подходят."""

from domain.pricing import format_rub
from schemas.settings import SniperSettings
from steam.schemas import OrderBook


def get_reject_reason(prices: OrderBook, kf: float, settings: SniperSettings) -> str | None:
    """Почему предмет не стоит покупать. None — подходит."""
    if kf <= settings.min_spread:
        return f'спред {kf:g}% не больше {settings.min_spread:g}%'

    if prices.buy_order >= settings.max_buy_price:
        return f'дорогой, заявки от {format_rub(prices.buy_order)}'

    if prices.sell_order <= settings.cheap_price and kf <= settings.cheap_min_spread:
        return f'дешёвый ({format_rub(prices.sell_order)}), спред {kf:g}% не больше {settings.cheap_min_spread:g}%'

    return None
