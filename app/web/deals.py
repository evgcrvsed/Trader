from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Request

from domain.deals import Trade, attach_lots
from domain.pricing import format_rub
from services.account import AccountService
from services.deal import DealService
from services.lot import LotService
from services.order import OrderService
from web.render import render

PAGE_SIZE = 100
KINDS = {
    'all': 'Все сделки',
    'reselling': 'Сейчас перепродаю',
    'flips': 'Купили и продали',
    'held': 'Купили, ещё не продали',
    'orders': 'Купил бот по заявкам',
    'sales': 'Продали без покупки',
}

router = APIRouter()


def is_of_kind(trade: Trade, kind: str, bought: set[int]) -> bool:
    if kind == 'orders':
        return trade.purchase is not None and trade.purchase.id in bought
    if kind == 'reselling':
        return trade.lot is not None
    if kind == 'flips':
        return trade.profit is not None
    if kind == 'held':
        return trade.sale is None
    if kind == 'sales':
        return trade.purchase is None
    return True


def explain(trade: Trade) -> str:
    """Откуда взялись цифры в строке, словами."""
    lines = []
    if trade.purchase:
        lines.append(f'Ты заплатил {format_rub(trade.purchase.money)}, комиссия маркета уже внутри.')
    if trade.sale:
        lines.append(f'Тебе в кошелёк пришло {format_rub(trade.sale.money)}. Покупатель заплатил больше: 15% забирают Steam и игра, с дешёвых предметов доля больше.')
        if trade.purchase:
            lines.append(f'Продал через {(trade.sale.made_at - trade.purchase.made_at).days} дн. после покупки.')
    elif trade.lot:
        fee = trade.lot.price - trade.lot.seller_price
        lines.append(
            f'Сейчас стоит {format_rub(trade.lot.price)}, столько заплатит покупатель. '
            f'Из них {format_rub(fee)} заберут Steam и игра, тебе придёт {format_rub(trade.lot.seller_price)}.',
        )
    else:
        lines.append('Продажи в истории пока нет, и на маркете предмет сейчас не стоит.')

    profit = trade.profit if trade.sale else trade.expected_profit
    if profit is not None:
        income = trade.sale.money if trade.sale else trade.lot.seller_price
        word = 'Прибыль' if trade.sale else 'Прибыль, если купят сейчас'
        lines.append(f'{word}: {format_rub(income)} − {format_rub(trade.purchase.money)} = {format_rub(profit)}.')
    elif trade.purchase is None:
        lines.append('Покупки этого предмета в истории нет, поэтому прибыль не считаю: это выпало само или куплено давно.')
    return '\n'.join(lines)


@router.get('/deals')
def deals_page(request: Request, q: str = '', kind: str = 'all', page: int = 1):
    service = DealService()
    trades = service.get_trades()
    attach_lots(trades, LotService().get_all())
    accounts = AccountService().get_all()
    bought = {trade.purchase.id for account in accounts for trade in OrderService(account.id).get_purchases()} if kind == 'orders' else set()
    found = [trade for trade in trades if is_of_kind(trade, kind, bought) and q.strip().lower() in trade.last.name.lower()]
    if kind == 'reselling':
        found.sort(key=lambda trade: trade.expected_profit, reverse=True)
    page = max(1, page)
    shown = found[(page - 1) * PAGE_SIZE:page * PAGE_SIZE]

    month_ago = datetime.now(UTC) - timedelta(days=30)
    return render(
        request, 'deals.html', page='deals',
        trades=shown,
        items=service.get_items(shown),
        explain=explain,
        month_income=sum(trade.sale.money for trade in trades if trade.sale and trade.sale.made_at >= month_ago),
        profit=sum(trade.profit or 0 for trade in trades),
        expected_profit=sum(trade.expected_profit or 0 for trade in trades),
        held=sum(trade.purchase.money for trade in trades if trade.sale is None),
        since=min((trade.purchase or trade.sale).made_at for trade in trades) if trades else None,
        is_loading=any(account.old_deals_page for account in accounts),
        kinds=KINDS, kind=kind, query=q, count=len(found),
        newer=request.url.include_query_params(page=page - 1) if page > 1 else None,
        older=request.url.include_query_params(page=page + 1) if page * PAGE_SIZE < len(found) else None,
    )
