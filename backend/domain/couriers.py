"""Выгодно ли купить необычного курьера ради гемов внутри."""

from dataclasses import dataclass

from domain.pricing import get_seller_price
from schemas.courier import CourierLotRead
from schemas.market_item import MarketItemRead
from steam.schemas import WalletInfo

HAMMER = "Master Artificer's Hammer"  # вынимает гемы, а сам курьер пропадает


@dataclass
class Gem:
    name: str
    price: int = 0  # за сколько его покупают. 0 — за год ни разу не купили
    income: int = 0  # сколько придёт нам после комиссии
    sold_year: int = 0


@dataclass
class CourierDeal:
    lot: CourierLotRead
    gems: list[Gem]
    hammer: int

    @property
    def cost(self) -> int:
        return self.lot.price + self.hammer

    @property
    def best_gem(self) -> Gem:
        return max(self.gems, key=lambda gem: gem.income, default=Gem(''))

    @property
    def profit(self) -> int:
        """Если молот вынет только один гем, самый дорогой."""
        return self.best_gem.income - self.cost

    @property
    def full_profit(self) -> int:
        """Если вынутся все."""
        return sum(gem.income for gem in self.gems) - self.cost

    @property
    def margin(self) -> float:
        return self.profit / self.cost * 100


def estimate_gem(name: str, item: MarketItemRead | None, wallet: WalletInfo) -> Gem:
    """Гемы покупают редко, поэтому верим не лотам, а покупкам: за месяц или хотя бы за год."""
    usual = item and (item.usual_price or item.year_price)
    if not usual:
        return Gem(name)
    price = min(usual, item.sell_order - 1)
    return Gem(name, price, get_seller_price(price, wallet), item.sold_year or 0)


def estimate(lot: CourierLotRead, items: dict[str, MarketItemRead], wallet: WalletInfo) -> CourierDeal:
    hammer = items.get(HAMMER)
    return CourierDeal(lot, [estimate_gem(name, items.get(name), wallet) for name in lot.gems], hammer.sell_order if hammer else 0)
