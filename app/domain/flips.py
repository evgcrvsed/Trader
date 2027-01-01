"""Прикидка перепродажи: купить по своей заявке и продать по обычной цене."""

from dataclasses import dataclass

from domain.demand import Demand, get_demand_by_sales
from domain.pricing import get_seller_price
from domain.sales import get_fair_price
from schemas.market_item import MarketItemRead
from steam.models import GameOptions
from steam.schemas import WalletInfo

MIN_MARGIN = 30  # %, при меньшем наваре любая просадка цены съедает весь заработок
GOOD_MARGIN = 50  # %, ради большего заявку не опускаем: так дёшево почти не отдают, и за год выходит меньше
MARKUP = 1.5  # во столько раз дороже обычного можно выставить купленное. Самый дешёвый лот бывает и в десять раз дороже
# Дёшево тут отдают, только когда верхние заявки выкупили, поэтому своя пригодится и ниже чужих.
# В остальных играх такие продажи достаются тому, чья заявка самая высокая
PATIENT_GAMES = {GameOptions.TF2.app_id}


@dataclass
class Flip:
    item: MarketItemRead
    cost: int  # наша заявка
    sale_price: int  # заплатит наш покупатель
    income: int  # придёт нам после комиссии

    @property
    def is_first(self) -> bool:
        """Встанет ли заявка первой. Если нет, она ждёт, пока выкупят верхние."""
        return self.cost > self.item.buy_order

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
    cost = get_order_price(item.app_id, item.buy_order, sale_price, wallet)
    return Flip(item, cost, sale_price, get_seller_price(sale_price, wallet))


def get_order_price(app_id: str, best_order: int, sale_price: int, wallet: WalletInfo) -> int:
    """На копейку выше лучшей чужой заявки, а там, где есть смысл ждать, — ещё и так, чтобы навар был от 30 до 50%."""
    price = best_order + 1
    if app_id in PATIENT_GAMES:
        price = min(max(price, get_order_for(GOOD_MARGIN, sale_price, wallet)), get_highest_order(sale_price, wallet))
    return max(price, wallet.lowest_price)


def get_highest_order(sale_price: int, wallet: WalletInfo) -> int:
    """До какой цены можно поднять заявку, чтобы перепродажа ещё окупалась."""
    return get_order_for(MIN_MARGIN, sale_price, wallet)


def get_order_for(margin: int, sale_price: int, wallet: WalletInfo) -> int:
    """Сколько заплатить, чтобы на перепродаже заработать столько процентов."""
    return int(get_seller_price(sale_price, wallet) / (1 + margin / 100))
