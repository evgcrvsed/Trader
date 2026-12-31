"""Прикидка перепродажи: купить по заявке, продать самым дешёвым лотом."""

from dataclasses import dataclass

from domain.pricing import get_seller_price
from schemas.market_item import MarketItemRead
from steam.schemas import WalletInfo


@dataclass
class Flip:
    item: MarketItemRead
    cost: int  # встаём первыми в очередь заявок
    sale_price: int  # заплатит наш покупатель
    income: int  # придёт нам после комиссии

    @property
    def profit(self) -> int:
        return self.income - self.cost

    @property
    def margin(self) -> float:
        """Сколько процентов заработаем на вложенные деньги."""
        return self.profit / self.cost * 100


def estimate(item: MarketItemRead, wallet: WalletInfo) -> Flip:
    """Продать надеемся не дороже, чем предмет обычно покупают, даже если лоты сейчас стоят больше."""
    cost = max(item.buy_order + 1, wallet.lowest_price)
    sale_price = item.sell_order - 1
    if item.usual_price:
        sale_price = min(sale_price, item.usual_price)
    return Flip(item, cost, sale_price, get_seller_price(sale_price, wallet))
