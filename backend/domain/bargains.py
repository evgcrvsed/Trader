"""Какую игру выгодно купить ради карточек, которые из неё выпадут."""

from dataclasses import dataclass, field
from enum import StrEnum

from domain.pricing import get_junk_price, get_seller_price
from schemas.bargain import CardRead, OfferRead
from schemas.market_item import MarketItemRead
from steam.schemas import WalletInfo

STEAM = '753'  # карточки — предметы самого Steam
SMALLEST_SET = 5  # меньше карточек в наборе не бывает. Нашлось меньше — остальных сейчас никто не продаёт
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


@dataclass
class Bargain:
    offer: OfferRead
    games: list[GameCards]  # из набора игр — только те, которых ещё нет

    @property
    def drops(self) -> int:
        return sum(game.drops for game in self.games)

    @property
    def income(self) -> int:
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


def count_drops(size: int) -> int:
    """Половина набора с округлением вверх: из семи карточек Atomic Heart выпадает четыре, из девяти карточек Icarus — пять."""
    return (size + 1) // 2


def collect(app_id: str, cards: list[Card]) -> GameCards:
    """Какие именно карточки выпадут, заранее не известно, поэтому считаем по средней."""
    size = max(len(cards), SMALLEST_SET)
    return GameCards(app_id, size, round(sum(card.income for card in cards) / len(cards) * count_drops(size)), cards=cards)


def estimate_card(card: CardRead, item: MarketItemRead | None, wallet: WalletInfo, market_minimum: int) -> Card:
    """Продаём на копейку дешевле самого дешёвого лота, но не дороже, чем её обычно покупают."""
    price = card.price - 1
    if item:
        price = min(price, item.usual_price or 0)  # за месяц никто не купил — не купят и нашу
    return Card(card, item, get_income(price, wallet, market_minimum))


def get_income(price: int, wallet: WalletInfo, market_minimum: int) -> int:
    """Сколько придёт с продажи по этой цене. Мусор продавец не выставляет."""
    return 0 if price <= get_junk_price(market_minimum) else get_seller_price(price, wallet)
