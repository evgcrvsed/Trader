"""Какие заявки на покупку держать и когда их переставлять."""

import re
from collections.abc import Iterable

from domain.demand import HOT_SALES, Demand
from domain.flips import MIN_MARGIN, Flip, estimate
from schemas.market_item import ItemKey, MarketItemRead
from steam.models import GameOptions
from steam.schemas import OrderBook, WalletInfo

# У скинов оружия в названии есть степень износа. Шапки и инструменты TF2 прибыли владельцу не приносили
SKIN = re.compile(r'\((Factory New|Minimal Wear|Field-Tested|Well-Worn|Battle Scarred)\)$')
STRICT_MARGIN = 40  # %, навар вне TF2: за неделю до продажи цена может просесть
LOWEST_MARGIN = 25  # %, при меньшем стоящую заявку снимаем в любом случае
MIN_YEAR_SALES = 12  # если покупают реже, обычная цена держится на нескольких сделках, и верить ей нельзя
TOLERANCE = 0.03  # из-за копеек заявку не трогаем: новая встаёт в очередь последней


def choose(flips: Iterable[Flip], max_price: int, min_profit: int) -> list[Flip]:
    """Всё, что окупится, сначала самое выгодное."""
    good = [flip for flip in flips if is_good(flip) and flip.cost <= max_price and flip.profit >= min_profit]
    return sorted(good, key=lambda flip: (-get_worth(flip), flip.item.name))


def is_good(flip: Flip) -> bool:
    """Дешёвая продажа достаётся самой высокой заявке. Из первых восьми покупок бота все пришлись на заявки, стоявшие первыми,
    хотя остальных было вдвое больше. Поэтому, если первое место уже невыгодно, заявку не держим.
    """
    item = flip.item
    if not item.sold or (item.sold_year or 0) < MIN_YEAR_SALES:
        return False
    if not flip.is_first:
        return False
    if item.app_id == GameOptions.TF2.app_id:
        return flip.margin >= MIN_MARGIN and SKIN.search(item.name) is not None
    # В остальных играх купленное неделю нельзя продать. Поэтому берём только то, что покупают каждую неделю
    # и на чём в прошлом году вышло бы заработать
    return flip.margin >= STRICT_MARGIN and flip.demand != Demand.COLD and (item.trades_profit or 0) > 0


def fit(plan: list[Flip], limit: int, prices: dict[ItemKey, int]) -> list[Flip]:
    """Самое выгодное, что помещается в предел Steam для суммы всех заявок. prices — почём стоят те, что уже поставлены.

    Когда деньги ушли в товар, предел падает вместе с балансом. Стоящие заявки Steam не трогает, но новых не примет,
    пока не снимешь лишние. Тогда выбираем, что выгоднее: оставить всё как есть или снять лишние ради новых.
    """
    fitting, room = [], limit
    for flip in plan:
        price = prices.get(flip.item.key, flip.cost)
        if price <= room:
            room -= price
            fitting.append(flip)
    if sum(prices.values()) > limit:
        standing = [flip for flip in plan if flip.item.key in prices]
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


def is_too_expensive(price: int, flip: Flip) -> bool:
    """Предмет подешевел, и с такой заявкой перепродажа почти не окупится: снимаем, даже если новую поставить пока нельзя."""
    return flip.income < price * (1 + LOWEST_MARGIN / 100)


def is_worth_checking(price: int, item: MarketItemRead, book: OrderBook, wallet: WalletInfo, min_profit: int) -> bool:
    """Пора ли узнать точную цену: судя по стакану через прокси, с заявкой за price придётся что-то делать.

    item — предмет с последней точной ценой, book — стакан прямо сейчас. Пересчитанная цена неточная, поэтому решать по ней
    нельзя, а мелких перемен в ней не видно. Не изменилось ничего — значит, прежнее решение в силе.
    """
    if book.buy_order < price and not book.is_order_at(price):  # не видно даже нашей: похоже, по ней уже купили
        return True
    if book.near_count > 1 and price - item.buy_order > book.near:
        return True  # рядом с нашей никого не было, а теперь кто-то есть. Кто из них выше, отсюда не видно
    best, lot = item.buy_order, item.sell_order
    if not book.is_order_at(max(best, price)):  # лучшей могла быть и наша
        best = price - 1 if book.is_order_at(price) else book.buy_order
    if not book.is_lot_at(lot):
        lot = book.sell_order
    if (best, lot) == (item.buy_order, item.sell_order):
        return False
    flip = estimate(item.model_copy(update={'buy_order': best, 'sell_order': lot}), wallet)
    is_bad = not is_good(flip) or flip.profit < min_profit or is_too_expensive(price, flip)
    return is_bad or should_move(price, flip.cost, best)


def should_move(price: int, wanted: int, best_order: int) -> bool:
    """Заявка стоит price, а ставили бы сейчас wanted. Переставляем, если она слишком дорогая или снова может стать первой."""
    if price < best_order < wanted:
        return True
    return abs(wanted - price) > price * TOLERANCE
