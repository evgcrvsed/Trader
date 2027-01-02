"""Какую игру выгодно купить ради карточек, которые из неё выпадут."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from functools import cached_property
from math import inf

from domain.pricing import get_seller_price
from domain.sales import get_fair_price
from schemas.bargain import CardRead, OfferRead
from schemas.market_item import MarketItemRead
from steam.schemas import WalletInfo

STEAM = '753'  # карточки — предметы самого Steam
SMALLEST_SET = 5  # меньше карточек в наборе не бывает. Нашлось меньше — остальных сейчас никто не продаёт
MIN_SALES = 2  # за месяц: карточку, которую покупают реже, можно и не продать
MANY_SALES = 30  # покупают чаще раза в день: такую цену накрутить трудно, и за месяц ей можно верить
LUCK = 0.6  # игра должна окупаться чаще, чем нет
MIN_MARGIN = 0.3  # от цены: ради меньшего дорогую игру покупать незачем
STEP = 10  # копеек: точнее вероятность считать незачем
HOPE = 0.75  # примерная цена ошибается, поэтому на маркете проверяем и тех, кто по ней немного не окупается


@dataclass
class Card:
    """Карточка набора: за сколько её продадим и сколько придёт."""

    card: CardRead
    item: MarketItemRead | None  # продажи, если их уже узнали
    income: int


class Precision(StrEnum):
    """Насколько точно известно, сколько придёт за карточки."""

    ROUGH = 'rough'  # примерная средняя цена с steam.tools
    LOTS = 'lots'  # сколько за каждую просят на маркете
    SALES = 'sales'  # почём их на самом деле покупают


@dataclass
class GameCards:
    app_id: str
    size: int  # сколько карточек в наборе
    income: int  # сколько придёт за те, что выпадут
    is_rough: bool = False  # знаем только примерную среднюю цену
    name: str = ''
    cards: list[Card] = field(default_factory=list)  # пусто — подробности не загружали

    @property
    def drops(self) -> int:
        """Выпадает половина набора, остальное собирают обменом."""
        return count_drops(self.size)

    @property
    def incomes(self) -> list[int]:
        """Сколько придёт за каждую карточку набора. Тех, кого сейчас не продают, считаем по самой дешёвой."""
        known = [card.income for card in self.cards]
        return known + [min(known)] * (self.size - len(known))


@dataclass
class Bargain:
    offer: OfferRead
    games: list[GameCards]  # из набора игр — только те, которых ещё нет

    @property
    def drops(self) -> int:
        return sum(game.drops for game in self.games)

    @property
    def income(self) -> int:
        """Сколько придёт в среднем."""
        return sum(game.income for game in self.games)

    @property
    def profit(self) -> int:
        return self.income - self.offer.price

    @property
    def margin(self) -> float:
        return self.profit / self.offer.price * 100 if self.offer.price else 0

    @property
    def precision(self) -> Precision:
        """Набор игр известен так же точно, как самая непроверенная из них."""
        if any(game.is_rough for game in self.games):
            return Precision.ROUGH
        is_sold = all(game.cards and all(card.item for card in game.cards) for game in self.games)
        return Precision.SALES if is_sold else Precision.LOTS

    @property
    def has_hope(self) -> bool:
        return self.income >= self.offer.price * HOPE

    @cached_property
    def chance(self) -> float | None:
        """С какой вероятностью карточки окупят цену. None — о каждой карточке ещё не узнавали.

        Какие выпадут, решает случай. Если вся выгода в одной дорогой, она может и не попасться, и средняя цена тут обманывает.
        """
        if self.precision is Precision.ROUGH or not all(game.cards for game in self.games):
            return None
        goal = self.offer.price // STEP
        sums = {0: 1.0}  # сколько уже набралось -> с какой вероятностью. Всё, что не меньше цены, считаем вместе
        for game in self.games:
            share = 1 / game.size
            for _ in range(game.drops):
                spread: defaultdict[int, float] = defaultdict(float)
                for total, chance in sums.items():
                    for income in game.incomes:
                        spread[min(goal, total + income // STEP)] += chance * share
                sums = spread
        return sums.get(goal, 0.0)

    def is_good(self, min_profit: int) -> bool:
        """Стоит ли покупать: заработок достаточный, и держится он не на везении."""
        return self.profit >= max(min_profit, self.offer.price * MIN_MARGIN) and (self.chance is None or self.chance >= LUCK)


def choose_to_buy(bargains: Iterable[Bargain], money: float = inf) -> list[Bargain]:
    """Что купить на эти деньги: сначала то, где каждый рубль принесёт больше.

    Одну и ту же игру продают и отдельно, и в наборах, но карточки из неё выпадут только один раз.
    """
    chosen: list[Bargain] = []
    games: set[str] = set()
    for bargain in sorted(bargains, key=lambda bargain: bargain.margin, reverse=True):
        app_ids = {game.app_id for game in bargain.games}
        if bargain.offer.price <= money and games.isdisjoint(app_ids):
            chosen.append(bargain)
            games |= app_ids
            money -= bargain.offer.price
    return chosen


def count_drops(size: int) -> int:
    """Половина набора с округлением вверх: из семи карточек Atomic Heart выпадает четыре, из девяти карточек Icarus — пять."""
    return (size + 1) // 2


def collect(app_id: str, cards: list[Card]) -> GameCards:
    """Какие именно карточки выпадут, заранее не известно, поэтому считаем по средней."""
    game = GameCards(app_id, max(len(cards), SMALLEST_SET), 0, cards=cards)
    game.income = round(sum(game.incomes) / game.size * game.drops)
    return game


def estimate_card(card: CardRead, item: MarketItemRead | None, wallet: WalletInfo, lowest_price: int) -> Card:
    """Продаём на копейку дешевле самого дешёвого лота, но не дороже, чем её обычно покупают."""
    price = card.price - 1
    if item:  # страницу карточки читаем позже списка, поэтому и цена лота там свежее
        price = min(price, item.sell_order - 1, get_usual_price(item))
    return Card(card, item, get_income(price, wallet, lowest_price))


def get_usual_price(item: MarketItemRead) -> int:
    """За сколько карточку обычно покупают. 0 — почти не покупают."""
    sold = item.sold or 0
    if sold < MIN_SALES:
        return 0
    return (item.usual_price if sold >= MANY_SALES else get_fair_price(item.usual_price, item.year_price)) or 0


def get_income(price: int, wallet: WalletInfo, lowest_price: int) -> int:
    """Сколько придёт с продажи по этой цене. Дешевле lowest_price бот не выставляет."""
    return 0 if price <= lowest_price else get_seller_price(price, wallet)


def get_full_price(price: int, discount: int) -> int:
    """Сколько игра стоила до скидки. Магазин называет цену целыми рублями."""
    return round(price / (1 - discount / 100) / 100) * 100 if discount < 100 else price
