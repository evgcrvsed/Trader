"""Прикидка перепродажи: купить по заявке, продать самым дешёвым лотом."""

from dataclasses import dataclass

from domain.demand import Demand, get_demand_by_sales
from domain.pricing import get_seller_price
from domain.sales import Sales
from schemas.market_item import MarketItemRead
from steam.schemas import WalletInfo

MIN_MARGIN = 20  # %, меньше не окупает возни


@dataclass
class Flip:
    item: MarketItemRead
    cost: int  # по такой цене заявка и правда сработает
    sale_price: int  # заплатит наш покупатель
    income: int  # придёт нам после комиссии
    low_income: int | None  # придёт, если предмет к продаже подешевеет. None — его давно не покупали, судить не по чему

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
    def low_profit(self) -> int | None:
        return None if self.low_income is None else self.low_income - self.cost

    @property
    def low_margin(self) -> float | None:
        return None if self.low_profit is None else self.low_profit / self.cost * 100

    @property
    def is_reliable(self) -> bool:
        """Останемся в плюсе, даже если цена просядет."""
        return self.low_profit is not None and self.low_profit > 0


def can_pay_off(sales: Sales, wallet: WalletInfo) -> bool:
    """Стоит ли узнавать цену: выгоднее, чем по продажам за месяц, estimate() всё равно не насчитает."""
    if get_demand_by_sales(sales.sold) == Demand.COLD:
        return False
    return get_seller_price(sales.usual_price, wallet) >= sales.cheap_price * (1 + MIN_MARGIN / 100)


def estimate(item: MarketItemRead, wallet: WalletInfo) -> Flip:
    """Лучшая заявка бывает такой низкой, что за неё никто не отдаёт, а лоты — такими дорогими, что их не берут.

    Поэтому обе цены сверяем с настоящими продажами.
    """
    cost = max(item.buy_order + 1, item.cheap_price or 0, wallet.lowest_price)
    sale_price = item.sell_order - 1
    if item.usual_price:
        sale_price = min(sale_price, item.usual_price)
    low_income = get_seller_price(min(sale_price, item.low_price), wallet) if item.low_price else None
    return Flip(item, cost, sale_price, get_seller_price(sale_price, wallet), low_income)
