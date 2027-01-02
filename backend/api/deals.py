from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Self

from fastapi import APIRouter, Query
from pydantic import BaseModel

from api.common import PAGE_SIZE, ItemView, get_page
from domain.deals import Forecast, Trade, attach_lots
from domain.demand import Demand
from schemas.deal import DealRead
from schemas.lot import LotRead
from services.account import AccountService
from services.deal import DealService
from services.lot import LotService
from services.order import OrderService

router = APIRouter()


class EventView(BaseModel):
    money: int
    made_at: datetime


class TradeView(BaseModel):
    """Предмет целиком: за сколько купили и сколько за него получили или ещё получим."""

    id: int
    item: ItemView
    purchase: EventView | None
    sale: EventView | None
    lot_price: int | None  # сколько заплатит покупатель, если предмет сейчас на продаже
    lot_income: int | None
    forecast_price: int | None  # за сколько выставим купленное, которого на продаже ещё нет, если цены не изменятся
    forecast_income: int | None
    sellable_at: datetime | None  # раньше Steam продать его не разрешит. None — уже можно
    demand: Demand | None  # насколько быстро его купят
    profit: int | None
    is_expected: bool  # прибыль ещё не получена
    is_own: bool  # куплено не для перепродажи

    @classmethod
    def of(cls, trade: Trade, look: DealRead, bought: set[int]) -> Self:
        purchase, sale, lot, forecast = trade.purchase, trade.sale, trade.lot, trade.forecast
        is_held = purchase and not (sale or lot) and trade.sellable_at > datetime.now(UTC)
        return cls(
            id=trade.last.id,
            item=ItemView.of(look.app_id, look.name, look.title, look.kind, look.icon),
            purchase=EventView(money=purchase.money, made_at=purchase.made_at) if purchase else None,
            sale=EventView(money=sale.money, made_at=sale.made_at) if sale else None,
            lot_price=lot.price if lot else None, lot_income=lot.seller_price if lot else None,
            forecast_price=forecast.price if forecast else None, forecast_income=forecast.income if forecast else None,
            sellable_at=trade.sellable_at if is_held else None, demand=trade.demand,
            profit=trade.profit if sale else trade.expected_profit, is_expected=sale is None,
            is_own=sale is None and not is_reselling(trade, bought),
        )


def get_bought() -> set[int]:
    """Покупки, которые сделал бот."""
    return {trade.purchase.id for account in AccountService().get_all() for trade in OrderService(account.id).get_purchases()}


def is_reselling(trade: Trade, bought: set[int]) -> bool:
    """Куплено на перепродажу и ещё не продано. Остальное непроданное владелец купил себе: в товар его не считаем."""
    return trade.sale is None and (trade.lot is not None or trade.purchase.id in bought)


def is_wanted(trade: Trade) -> bool:
    """Есть ли на то, что продаём, спрос. Без него дорогая вещь обещала бы заработок, которого можно и не дождаться."""
    return trade.demand in (Demand.HOT, Demand.WARM)


def is_of_kind(trade: Trade, kind: str, bought: set[int]) -> bool:
    if kind == 'orders':
        return trade.purchase is not None and trade.purchase.id in bought
    if kind == 'reselling':
        return is_reselling(trade, bought)
    if kind == 'flips':
        return trade.profit is not None
    if kind == 'own':
        return trade.sale is None and not is_reselling(trade, bought)
    if kind == 'sales':
        return trade.purchase is None
    return True


def load_trades(lots: list[LotRead], bought: set[int] = frozenset()) -> list[Trade]:
    """Сделки вместе с лотами, на которых купленное сейчас стоит. bought — покупки бота: что ещё не выставлено, оценим по нынешним ценам."""
    trades = DealService().get_trades()
    attach_lots(trades, lots)
    waiting = [trade for trade in trades if trade.sale is None and trade.lot is None and trade.purchase.id in bought]
    if waiting:
        flips = OrderService.get_prospects({trade.purchase.key for trade in waiting})
        for trade in waiting:
            if flip := flips.get(trade.purchase.key):
                trade.forecast = Forecast(flip.sale_price, flip.income, flip.demand)
    return trades


def view(trades: list[Trade], bought: set[int]) -> list[TradeView]:
    looks = DealService().get_items(trades)
    return [TradeView.of(trade, looks[trade.last.id], bought) for trade in trades]


def sum_days(trades: list[Trade], days: int) -> list[dict]:
    """Сколько пришло и сколько потрачено за каждый из последних дней, по часам владельца."""
    income: dict[date, int] = defaultdict(int)
    spent: dict[date, int] = defaultdict(int)
    for trade in trades:
        if trade.sale:
            income[trade.sale.made_at.astimezone().date()] += trade.sale.money
        if trade.purchase:
            spent[trade.purchase.made_at.astimezone().date()] += trade.purchase.money
    today = datetime.now().date()
    return [
        {'date': day.isoformat(), 'income': income[day], 'spent': spent[day]}
        for day in (today - timedelta(days=back) for back in reversed(range(days)))
    ]


@router.get('/deals')
def get_deals(q: str = '', kind: str = 'all', page: Annotated[int, Query(ge=1)] = 1):
    bought = get_bought()
    trades = load_trades(LotService().get_all(), bought)
    found = [trade for trade in trades if is_of_kind(trade, kind, bought) and q.strip().lower() in trade.last.name.lower()]
    if kind == 'reselling':
        found.sort(key=lambda trade: (not is_wanted(trade), -(trade.expected_profit or 0)))

    month_ago = datetime.now(UTC) - timedelta(days=30)
    return {
        'rows': view(get_page(found, page), bought),
        'count': len(found),
        'page_size': PAGE_SIZE,
        'month_income': sum(trade.sale.money for trade in trades if trade.sale and trade.sale.made_at >= month_ago),
        'profit': sum(trade.profit or 0 for trade in trades),
        'expected_profit': sum(trade.expected_profit or 0 for trade in trades if is_wanted(trade)),
        'doubtful_profit': sum(trade.expected_profit or 0 for trade in trades if not is_wanted(trade)),  # спроса на это нет
        'invested': sum(trade.purchase.money for trade in trades if is_reselling(trade, bought)),
        'since': min((trade.purchase or trade.sale).made_at for trade in trades) if trades else None,
        'is_loading': any(account.old_deals_page for account in AccountService().get_all()),
    }
