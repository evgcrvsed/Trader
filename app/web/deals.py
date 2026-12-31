from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Request

from domain.deals import Trade
from services.account import AccountService
from services.deal import DealService
from services.lot import LotService
from web.render import render

PAGE_SIZE = 100
KINDS = {
    'all': 'Все сделки',
    'flips': 'Купили и продали',
    'held': 'Купили, ещё не продали',
    'sales': 'Продали без покупки',
}

router = APIRouter()


def is_of_kind(trade: Trade, kind: str) -> bool:
    if kind == 'flips':
        return trade.profit is not None
    if kind == 'held':
        return trade.sale is None
    if kind == 'sales':
        return trade.purchase is None
    return True


@router.get('/deals')
def deals_page(request: Request, q: str = '', kind: str = 'all', page: int = 1):
    service = DealService()
    trades = service.get_trades()
    found = [trade for trade in trades if is_of_kind(trade, kind) and q.strip().lower() in trade.last.name.lower()]
    page = max(1, page)
    shown = found[(page - 1) * PAGE_SIZE:page * PAGE_SIZE]

    month_ago = datetime.now(UTC) - timedelta(days=30)
    return render(
        request, 'deals.html', page='deals',
        trades=shown,
        items=service.get_items(shown),
        on_sale={(lot.app_id, lot.name): lot.price for lot in LotService().get_all()},
        month_income=sum(trade.sale.money for trade in trades if trade.sale and trade.sale.made_at >= month_ago),
        profit=sum(trade.profit or 0 for trade in trades),
        held=sum(trade.purchase.money for trade in trades if trade.sale is None),
        since=min((trade.purchase or trade.sale).made_at for trade in trades) if trades else None,
        is_loading=any(account.old_deals_page for account in AccountService().get_all()),
        kinds=KINDS, kind=kind, query=q, count=len(found),
        newer=request.url.include_query_params(page=page - 1) if page > 1 else None,
        older=request.url.include_query_params(page=page + 1) if page * PAGE_SIZE < len(found) else None,
    )
