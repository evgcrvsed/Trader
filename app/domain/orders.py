"""Какие заявки на покупку держать и когда их переставлять."""

import re
from collections.abc import Iterable

from domain.demand import HOT_SALES
from domain.flips import MIN_MARGIN, Flip
from schemas.market_item import MarketItemRead

# У скинов оружия в названии есть степень износа. Шапки и инструменты TF2 прибыли владельцу не приносили
SKIN = re.compile(r'\((Factory New|Minimal Wear|Field-Tested|Well-Worn|Battle Scarred)\)$')
MIN_YEAR_SALES = 12  # если покупают реже, обычная цена держится на нескольких сделках, и верить ей нельзя
TOLERANCE = 0.03  # из-за копеек заявку не трогаем: новая встаёт в очередь последней


def choose(flips: Iterable[Flip], max_price: int) -> list[Flip]:
    """Всё, что окупится, сначала самое выгодное."""
    good = [flip for flip in flips if is_reliable(flip.item) and flip.margin >= MIN_MARGIN and flip.cost <= max_price]
    return sorted(good, key=lambda flip: (-get_worth(flip), flip.item.name))


def is_reliable(item: MarketItemRead) -> bool:
    return bool(item.sold) and (item.sold_year or 0) >= MIN_YEAR_SALES and SKIN.search(item.name) is not None


def fit(plan: list[Flip], limit: int, prices: dict[str, int]) -> list[Flip]:
    """Самое выгодное, что помещается в предел Steam для суммы всех заявок. prices — почём стоят те, что уже поставлены.

    Когда деньги ушли в товар, предел падает вместе с балансом. Стоящие заявки Steam не трогает, но новых не примет,
    пока не снимешь лишние. Тогда выбираем, что выгоднее: оставить всё как есть или снять лишние ради новых.
    """
    fitting, room = [], limit
    for flip in plan:
        price = prices.get(flip.item.name, flip.cost)
        if price <= room:
            room -= price
            fitting.append(flip)
    if sum(prices.values()) > limit:
        standing = [flip for flip in plan if flip.item.name in prices]
        return max(standing, fitting, key=get_value)
    return fitting


def get_value(flips: list[Flip]) -> float:
    """Насколько такой набор заявок выгоднее другого."""
    return sum(get_worth(flip) * flip.cost for flip in flips)


def get_worth(flip: Flip) -> float:
    """Как часто заявка срабатывала бы в прошлом году и сколько приносит каждый рубль: Steam ограничивает сумму заявок, а не их число.

    Если так дёшево за год ни разу не отдавали, судим по тому, часто ли предмет покупают. Проверено на прошлом:
    если ставить первыми заявки с самым большим наваром в рублях, выходит вдвое меньше.
    """
    return ((flip.item.trades or 0) + min(flip.item.sold, HOT_SALES) / 10) * flip.margin


def should_move(price: int, wanted: int, best_order: int) -> bool:
    """Заявка стоит price, а ставили бы сейчас wanted. Переставляем, если она слишком дорогая или снова может стать первой."""
    if price < best_order < wanted:
        return True
    return abs(wanted - price) > price * TOLERANCE
