from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from domain.flips import Flip, estimate
from domain.pricing import format_rub, get_junk_price
from services.market_item import MarketItemService
from services.settings import SettingsService
from steam.models import Currency, GameOptions
from steam.schemas import WalletInfo
from web.render import render

PAGE_SIZE = 100
SORTS = {
    'margin': ('Выгоднее, %', lambda flip: flip.margin),
    'profit': ('Выгоднее, ₽', lambda flip: flip.profit),
    'sold': ('Чаще покупают', lambda flip: flip.item.sold or 0),
    'price': ('Дороже', lambda flip: flip.cost),
}
SOLD = {0: 'Любые продажи', 5: 'От 5 в месяц', 30: 'От 30 в месяц', 100: 'От 100 в месяц'}

router = APIRouter()


def explain(flip: Flip) -> str:
    """Откуда взялись цифры в строке, словами."""
    item = flip.item
    usual = f' Обычно его покупают за {format_rub(item.usual_price)}.' if item.usual_price else ''
    return '\n'.join((
        f'Сейчас за предмет дают {format_rub(item.buy_order)}, заявок {item.orders_count}. Наша будет на копейку выше: {format_rub(flip.cost)}.',
        f'Самый дешёвый лот стоит {format_rub(item.sell_order)}, продавцов {item.sellers_count}.{usual}',
        f'Продадим за {format_rub(flip.sale_price)}, после комиссии придёт {format_rub(flip.income)}.',
        f'Чистыми: {format_rub(flip.income)} − {format_rub(flip.cost)} = {format_rub(flip.profit)}.',
    ))


def load_games(service: MarketItemService) -> list[dict]:
    """Игры из очереди парсера и те, что собирали раньше."""
    saved = {game.app_id: game for game in service.get_games()}
    queue = SettingsService().get_trade().parser.games
    titles = {game.app_id: game.title for game in GameOptions.all()}
    return [
        {'game': game, 'title': game.title or titles.get(app_id, f'Игра {app_id}'), 'is_queued': app_id in queue}
        for app_id in dict.fromkeys([*queue, *saved])
        if (game := saved.get(app_id) or service.get_game(app_id))
    ]


@router.get('/parser')
def parser_page(
    request: Request, game: str = '', q: str = '', sort: str = 'margin', sold: int = 5, show: str = 'profitable', page: int = 1,
):
    service = MarketItemService()
    games = load_games(service)
    app_id = game or (games[0]['game'].app_id if games else '')
    minimum = service.get_market_minimum()
    wallet = WalletInfo(currency=Currency.RUB, market_minimum=minimum // 3)

    flips = [estimate(item, wallet) for item in service.get_priced(app_id) if item.sell_order > get_junk_price(minimum)]
    found = [
        flip for flip in flips
        if q.strip().lower() in f'{flip.item.title} {flip.item.name} {flip.item.kind}'.lower()
        and (show == 'all' or (flip.profit > 0 and (flip.item.sold or 0) >= sold))
    ]
    found.sort(key=SORTS.get(sort, SORTS['margin'])[1], reverse=True)
    page = max(1, page)
    return render(
        request, 'parser.html', page='parser',
        games=games, app_id=app_id, explain=explain,
        flips=found[(page - 1) * PAGE_SIZE:page * PAGE_SIZE],
        count=len(found), priced=len(flips), profitable=sum(flip.profit > 0 for flip in flips),
        sorts={value: label for value, (label, _) in SORTS.items()}, sort=sort,
        sold_options=SOLD, sold=sold, show=show, query=q,
        newer=request.url.include_query_params(page=page - 1) if page > 1 else None,
        older=request.url.include_query_params(page=page + 1) if page * PAGE_SIZE < len(found) else None,
    )


@router.post('/parser/{app_id}/restart')
def restart_game(app_id: str):
    MarketItemService().restart(app_id)
    return RedirectResponse(f'/parser?game={app_id}', status_code=303)
