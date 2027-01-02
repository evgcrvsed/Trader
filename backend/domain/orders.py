"""Какие заявки на покупку держать и когда их переставлять."""

from collections.abc import Iterable

from domain.demand import HOT_SALES, WARM_SALES
from domain.flips import GOOD_MARGIN, MIN_MARGIN, Flip, estimate
from schemas.market_item import ItemKey, MarketItemRead
from steam.models import GameOptions
from steam.schemas import OrderBook, WalletInfo

# Большие рынки, где на прошлом годе проверили много сделок. В остальных играх цены чаще падают, и запас нужен больше
BIG_MARKETS = {game.app_id for game in (GameOptions.STEAM, GameOptions.CS, GameOptions.DOTA2, GameOptions.RUST, GameOptions.DST)}
OFTEN = 12  # раз в месяц
WEEKLY_MARGIN = 40  # %
RARE_MARGIN = 60
LIMIT_BALANCES = 10  # на большую сумму Steam заявок не разрешает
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
    if not item.sold or (item.sold_year or 0) < MIN_YEAR_SALES or (item.trades_profit or 0) < 0:
        return False
    return flip.is_first and flip.margin >= get_least_margin(item)


def get_least_margin(item: MarketItemRead) -> int:
    """С какого навара предмет окупается на самом деле: пока он лежит, цена может упасть, и часть навара съест.

    Проверено на прошлом годе: чем реже предмет покупают, тем больше нужен запас. В TF2 купленное продаётся сразу,
    в остальных играх только через неделю.
    """
    if item.app_id == GameOptions.TF2.app_id:
        return MIN_MARGIN
    if item.app_id not in BIG_MARKETS:
        return RARE_MARGIN
    if item.sold >= OFTEN:
        return MIN_MARGIN
    return WEEKLY_MARGIN if item.sold >= WARM_SALES else RARE_MARGIN


def fit(plan: list[Flip], limit: int, prices: dict[ItemKey, int]) -> list[Flip]:
    """Самое выгодное, что помещается в предел Steam для суммы всех заявок. prices — почём стоят те, что уже поставлены.

    Лучшая находка вытесняет самое слабое. Но если все вместе новые принесут не больше, чем то, что стоит, оставляем как есть:
    так бывает, когда деньги ушли в товар и предел упал вместе с балансом.
    """
    standing = [flip for flip in plan if flip.item.key in prices]
    others = [flip for flip in plan if flip.item.key not in prices]
    kept = standing + pick(others, limit - sum(prices.values()), prices)
    return max(kept, pick(plan, limit, prices), key=get_value)


def pick(flips: list[Flip], room: int, prices: dict[ItemKey, int]) -> list[Flip]:
    """По порядку всё, на что хватает места."""
    picked = []
    for flip in flips:
        price = prices.get(flip.item.key, flip.cost)
        if price <= room:
            room -= price
            picked.append(flip)
    return picked


def get_value(flips: list[Flip]) -> float:
    """Насколько такой набор заявок выгоднее другого."""
    return sum(get_worth(flip) * flip.cost for flip in flips)


def get_worth(flip: Flip) -> float:
    """Как часто заявка срабатывала бы в прошлом году и сколько приносит каждый рубль: Steam ограничивает сумму заявок, а не их число.

    Если так дёшево за год ни разу не отдавали, судим по тому, часто ли предмет покупают. Навар при этом считаем обычным:
    за 2 ₽ можно заказать и то, что стоит 500, только ждать пришлось бы вечно. Проверено на прошлом: если ставить первыми
    заявки с самым большим наваром в рублях, выходит вдвое меньше.
    """
    hope = min(flip.item.sold, HOT_SALES) / 10 * min(flip.margin, GOOD_MARGIN)
    return (flip.item.trades or 0) * flip.margin + hope


def is_too_expensive(price: int, flip: Flip) -> bool:
    """Предмет подешевел, и с такой заявкой перепродажа почти не окупится: снимаем, даже если новую поставить пока нельзя."""
    return flip.income < price * (1 + LOWEST_MARGIN / 100)


def is_worth_checking(price: int, item: MarketItemRead, book: OrderBook, wallet: WalletInfo, min_profit: int) -> bool:
    """Пора ли узнать точную цену: судя по стакану через прокси, с заявкой за price придётся что-то делать.

    item — предмет с последней точной ценой, book — стакан прямо сейчас. Пересчитанная цена неточная, поэтому решать по ней
    нельзя, а мелких перемен в ней не видно. Не изменилось ничего — значит, прежнее решение в силе.
    """
    best, lot = item.buy_order, item.sell_order
    if not book.is_order_at(max(best, price)):  # лучшей могла быть и наша
        best = price - 1 if book.is_order_at(price) else book.buy_order
    if not book.is_lot_at(lot):
        lot = book.sell_order
    flip = estimate(item.model_copy(update={'buy_order': best, 'sell_order': lot}), wallet)
    can_pay_off = is_good(flip) and flip.profit >= min_profit
    if not is_good(estimate(item, wallet)):  # заявку и так пора снять. Вопрос только в том, не стала ли она снова выгодной
        return can_pay_off
    if book.buy_order < price and not book.is_order_at(price):  # не видно даже нашей: похоже, по ней уже купили
        return True
    if book.near_count > 1 and price - item.buy_order > book.near:
        return True  # рядом с нашей никого не было, а теперь кто-то есть. Кто из них выше, отсюда не видно
    if (best, lot) == (item.buy_order, item.sell_order):
        return False
    return not can_pay_off or is_too_expensive(price, flip) or should_move(price, flip.cost, best)


def should_move(price: int, wanted: int, best_order: int) -> bool:
    """Заявка стоит price, а ставили бы сейчас wanted. Переставляем, если она слишком дорогая или снова может стать первой."""
    if price < best_order < wanted:
        return True
    return abs(wanted - price) > price * TOLERANCE
