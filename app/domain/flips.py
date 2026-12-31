"""Прикидка перепродажи: купить по заявке, продать самым дешёвым лотом."""

from dataclasses import dataclass

from domain.demand import Demand, get_demand_by_sales
from domain.pricing import get_seller_price
from schemas.market_item import MarketItemRead
from steam.schemas import WalletInfo


@dataclass
class Flip:
    item: MarketItemRead
    cost: int  # встаём первыми в очередь заявок
    sale_price: int  # заплатит наш покупатель
    income: int  # придёт нам после комиссии
    low_income: int  # придёт, если предмет к продаже подешевеет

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

    @property
    def low_profit(self) -> int:
        return self.low_income - self.cost

    @property
    def low_margin(self) -> float:
        return self.low_profit / self.cost * 100


def estimate(item: MarketItemRead, wallet: WalletInfo) -> Flip:
    """Продать надеемся не дороже, чем предмет обычно покупают, даже если лоты сейчас стоят больше."""
    cost = max(item.buy_order + 1, wallet.lowest_price)
    sale_price = item.sell_order - 1
    if item.usual_price:
        sale_price = min(sale_price, item.usual_price)
    low_price = min(sale_price, item.low_price or sale_price)
    return Flip(item, cost, sale_price, get_seller_price(sale_price, wallet), get_seller_price(low_price, wallet))
