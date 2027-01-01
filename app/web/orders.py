from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, ValidationError

from domain.orders import fit
from schemas.account import AccountRead
from schemas.settings import BuyerSettings
from services.account import AccountService
from services.order import GAMES, OrderService
from services.settings import SettingsService
from web.parser import SORTS, explain
from web.render import explain_errors, render
from web.settings import to_kopecks, to_rubles

PAGE_SIZE = 100
LIMIT = 10  # балансов: на большую сумму Steam заявок не разрешает
STANDING, WAITING = 'standing', 'waiting'  # что показать: уже стоящие заявки или очередь

Rubles = Annotated[Decimal, Field(gt=0, le=10_000_000)]

router = APIRouter()


class BuyerForm(BaseModel):
    """Настройки закупки в том виде, в каком их вводят: цены в рублях."""

    is_on: bool = False
    games: list[str] = []
    max_price: Rubles
    max_unsold: Rubles

    def to_settings(self) -> BuyerSettings:
        return BuyerSettings(is_on=self.is_on, games=self.games, max_price=to_kopecks(self.max_price), max_unsold=to_kopecks(self.max_unsold))


def to_form_values(settings: BuyerSettings) -> dict:
    return {'is_on': settings.is_on, 'games': settings.games, 'max_price': to_rubles(settings.max_price), 'max_unsold': to_rubles(settings.max_unsold)}


@router.get('/orders')
def orders_page(request: Request, show: str = '', q: str = '', sort: str = '', page: int = 1):
    return render_orders(request, show=show, q=q, sort=sort, page=page)


@router.post('/orders')
async def save_orders_settings(request: Request):
    form = await request.form()
    values = {name: value for name, value in form.items() if value != ''} | {'games': form.getlist('games')}
    try:
        buyer = BuyerForm.model_validate(values).to_settings()
    except ValidationError as error:
        return render_orders(request, values=values, errors=explain_errors(error))
    settings = SettingsService().get_trade()
    settings.buyer = buyer
    SettingsService().save_trade(settings)
    return render_orders(request, saved=True)


def pick_account() -> AccountRead | None:
    """Чьи заявки показать: того, кто торгует, а если торговля стоит — того, у кого они есть."""
    accounts = AccountService().get_all()
    return min(accounts, key=lambda account: (not account.is_trading, not OrderService(account.id).get_standing(), account.id), default=None)


def render_orders(
    request: Request, values: dict | None = None, errors: dict | None = None, saved: bool = False,
    show: str = '', q: str = '', sort: str = '', page: int = 1,
):
    trade = SettingsService().get_trade()
    settings = trade.buyer
    context = {
        'page': 'orders', 'values': to_form_values(settings) if values is None else values, 'errors': errors or {}, 'saved': saved, 'query': q,
        'is_running': request.app.state.trading.is_running, 'games': GAMES,
    }
    account = pick_account()
    if account is None:
        return render(request, 'orders.html', **context)

    sold = trade.seller.games if trade.seller.is_on else []
    context['not_sold'] = [game.title for game in GAMES if game.app_id in settings.games and game.app_id not in sold]
    service = OrderService(account.id)
    suitable = service.get_plan(settings, account.balance)
    standing = {order.key: order for order in service.get_standing()}
    bought = service.get_purchases()
    unsold = service.get_unsold_money()
    allowed = None if account.balance is None else account.balance * LIMIT
    plan = suitable if allowed is None else fit(suitable, allowed, {key: order.price for key, order in standing.items()})
    show = show if show in (STANDING, WAITING) else STANDING if standing else WAITING
    if show == STANDING:
        flips = service.get_flips(reversed(standing.values()), suitable)  # новые сверху
    else:
        flips = [flip for flip in plan if flip.item.key not in standing]
    found = [flip for flip in flips if q.strip().lower() in f'{flip.item.title} {flip.item.name} {flip.item.kind}'.lower()]
    if sort in SORTS:
        found.sort(key=SORTS[sort][1], reverse=True)
    page = max(1, page)
    return render(
        request, 'orders.html', status_code=400 if errors else 200, **context,
        explain=explain, flips=found[(page - 1) * PAGE_SIZE:page * PAGE_SIZE], standing=standing,
        is_on=settings.is_on, show=show, waiting=sum(flip.item.key not in standing for flip in plan),
        standing_total=sum(order.price for order in standing.values()),
        found=len(found), found_total=sum(flip.cost for flip in found), found_profit=sum(flip.profit for flip in found),
        extra=len(suitable) - len(plan), allowed=allowed,
        sorts={'': 'Сначала новые' if show == STANDING else 'В том порядке, как ставит бот'} | {value: label for value, (label, _) in SORTS.items()},
        sort=sort,
        bought=len(bought), unsold=unsold,
        sold=sum(trade.sale is not None for trade in bought), profit=sum(trade.profit or 0 for trade in bought),
        newer=request.url.include_query_params(page=page - 1) if page > 1 else None,
        older=request.url.include_query_params(page=page + 1) if page * PAGE_SIZE < len(found) else None,
    )
