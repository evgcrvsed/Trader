from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel

from api.common import PAGE_SIZE, get_game_title, get_page
from api.flips import SORTS, FlipView, find
from domain.orders import fit
from schemas.account import AccountRead
from services.account import AccountService
from services.order import OrderService
from services.settings import SettingsService

LIMIT = 10  # балансов: на большую сумму Steam заявок не разрешает

router = APIRouter()


class OrdersView(BaseModel):
    """Заявки на покупку: какие стоят в Steam и какие бот ещё поставит."""

    rows: list[FlipView] = []
    count: int = 0  # нашлось под фильтр
    page_size: int = PAGE_SIZE
    found_total: int = 0
    found_profit: int = 0
    is_on: bool
    standing: int = 0
    standing_total: int = 0
    waiting: int = 0
    extra: int = 0  # подходят, но в предел Steam уже не помещаются
    allowed: int | None = None
    bought: int = 0
    sold: int = 0
    profit: int = 0
    unsold: int = 0
    not_sold: list[str] = []  # игры, купленное в которых продавец не продаёт


def pick_buyer() -> AccountRead | None:
    """Чьи заявки показать: того, кто торгует, а если торговля стоит — того, у кого они есть."""
    accounts = AccountService().get_all()
    return min(accounts, key=lambda account: (not account.is_trading, not OrderService(account.id).get_standing(), account.id), default=None)


@router.get('/orders')
def get_orders(
    show: Literal['standing', 'waiting'] = 'standing', q: str = '', sort: str = '', page: Annotated[int, Query(ge=1)] = 1,
) -> OrdersView:
    trade = SettingsService().get_trade()
    settings = trade.buyer
    sold = trade.seller.games if trade.seller.is_on else []
    not_sold = [get_game_title(app_id) for app_id in settings.games if app_id not in sold]
    account = pick_buyer()
    if account is None:
        return OrdersView(is_on=settings.is_on, not_sold=not_sold)

    service = OrderService(account.id)
    suitable = service.get_plan(settings, account.balance)
    standing = {order.key: order for order in service.get_standing()}
    allowed = None if account.balance is None else account.balance * LIMIT
    plan = suitable if allowed is None else fit(suitable, allowed, {key: order.price for key, order in standing.items()})
    waiting = [flip for flip in plan if flip.item.key not in standing]
    flips = service.get_flips(reversed(standing.values()), suitable) if show == 'standing' else waiting  # новые сверху
    found = find(flips, q)
    if sort in SORTS:
        found.sort(key=SORTS[sort], reverse=True)

    bought = service.get_purchases()
    return OrdersView(
        rows=[
            FlipView.of(flip, standing[flip.item.key].placed_at if flip.item.key in standing else None) for flip in get_page(found, page)
        ],
        count=len(found), found_total=sum(flip.cost for flip in found), found_profit=sum(flip.profit for flip in found),
        is_on=settings.is_on, standing=len(standing), standing_total=sum(order.price for order in standing.values()),
        waiting=len(waiting), extra=len(suitable) - len(plan), allowed=allowed,
        bought=len(bought), sold=sum(trade.sale is not None for trade in bought), profit=sum(trade.profit or 0 for trade in bought),
        unsold=service.get_unsold_money(), not_sold=not_sold,
    )
