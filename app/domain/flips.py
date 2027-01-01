"""Прикидка перепродажи: встать первым в очередь покупателей и продать по обычной цене."""

from dataclasses import dataclass

from domain.demand import Demand, get_demand_by_sales
from domain.pricing import get_seller_price
from domain.sales import get_fair_price
from schemas.market_item import MarketItemRead
from steam.schemas import WalletInfo

MIN_MARGIN = 20  # %, меньше не окупает возни


@dataclass
class Flip:
    item: MarketItemRead
    cost: int  # наша заявка: на копейку выше лучшей чужой
    sale_price: int  # заплатит наш покупатель
    income: int  # придёт нам после комиссии

    @property
    def profit(self) -> int:
        return self.income - self.cost

    @property
    def margin(self) -> float:
        """Сколько процентов заработаем на вложенные деньги."""
        return self.profit / self.cost * 100

    @property
    def demand(self) -> Demand:
        return get_demand_by_sales(self.item.sold or 0)


def estimate(item: MarketItemRead, wallet: WalletInfo) -> Flip:
    """Лоты бывают такими дорогими, что их не берут, поэтому цену продажи сверяем с настоящими покупками."""
    sale_price = item.sell_order - 1
    if fair_price := get_fair_price(item.usual_price, item.year_price):
        sale_price = min(sale_price, fair_price)
    return Flip(item, get_order_price(item.buy_order, wallet), sale_price, get_seller_price(sale_price, wallet))


def get_order_price(best_order: int, wallet: WalletInfo) -> int:
    return max(best_order + 1, wallet.lowest_price)


def get_highest_share(fair_price: int, wallet: WalletInfo) -> float:
    """До какой доли обычной цены можно поднять заявку, чтобы перепродажа ещё окупалась."""
    return get_seller_price(fair_price, wallet) / (1 + MIN_MARGIN / 100) / fair_price
