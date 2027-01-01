from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from domain.demand import Demand
from domain.flips import Flip, estimate
from domain.pricing import format_rub, get_junk_price
from services.market_item import MarketItemService
from services.settings import SettingsService
from steam.models import GameOptions
from web.render import render

PAGE_SIZE = 100
SORTS = {
    'year': ('Больше за прошлый год', lambda flip: flip.item.trades_profit or 0),
    'low_margin': ('Надёжнее', lambda flip: (flip.low_margin is not None, flip.low_margin or 0)),
    'margin': ('Выгоднее, %', lambda flip: flip.margin),
    'profit': ('Выгоднее, ₽', lambda flip: flip.profit),
    'sold': ('Чаще покупают', lambda flip: flip.item.sold or 0),
    'price': ('Дороже', lambda flip: flip.cost),
}
DEMANDS = {
    'any': ('Любой спрос', tuple(Demand)),
    'warm': ('Горячие и средние', (Demand.HOT, Demand.WARM)),
    'hot': ('Только горячие', (Demand.HOT,)),
}
MARGINS = {20: 'Выгода от 20%', 40: 'Выгода от 40%', 70: 'Выгода от 70%', 100: 'Выгода от 100%'}  # меньше не окупает возни

router = APIRouter()


def explain(flip: Flip) -> str:
    """Откуда взялись цифры в строке, словами."""
    item = flip.item
    usual = f' Обычно его покупают за {format_rub(item.usual_price)}.' if item.usual_price else ''
    if flip.cost == item.buy_order + 1:
        order = f'Наша будет на копейку выше: {format_rub(flip.cost)}.'
    else:
        order = f'Но так дёшево его почти не отдают, поэтому считаем покупку по {format_rub(flip.cost)}.'
    lines = [
        f'Сейчас за предмет дают {format_rub(item.buy_order)}, заявок {item.orders_count}. {order}',
        f'Самый дешёвый лот стоит {format_rub(item.sell_order)}, продавцов {item.sellers_count}.{usual}',
        f'Продадим за {format_rub(flip.sale_price)}, после комиссии придёт {format_rub(flip.income)}.',
        f'Чистыми: {format_rub(flip.income)} − {format_rub(flip.cost)} = {format_rub(flip.profit)}.',
    ]
    if flip.low_income is None:
        lines.append('За месяц его ни разу не купили, поэтому насколько он дешевеет, неизвестно.')
    elif flip.low_income == flip.income:
        lines.append('Дешевле он обычно и не стоит, поэтому при просадке выйдет столько же.')
    else:
        lines.append(
            f'Если подешевеет до {format_rub(item.low_price)}: {format_rub(flip.low_income)} − {format_rub(flip.cost)} = {format_rub(flip.low_profit)}.',
        )
    return '\n'.join(lines)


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
    request: Request, game: str = '', q: str = '', sort: str = 'year', demand: str = 'warm', margin: int = min(MARGINS), safe: str = '1',
    page: int = 1,
):
    service = MarketItemService()
    games = load_games(service)
    app_id = game or (games[0]['game'].app_id if games else '')
    minimum = service.get_market_minimum()
    wallet = service.get_wallet()

    priced = [item for item in service.get_priced(app_id) if item.sell_order > get_junk_price(minimum)]
    flips = [flip for item in priced if (flip := estimate(item, wallet)).margin >= max(margin, min(MARGINS))]
    found = [
        flip for flip in flips
        if q.strip().lower() in f'{flip.item.title} {flip.item.name} {flip.item.kind}'.lower()
        and flip.demand in DEMANDS.get(demand, DEMANDS['any'])[1]
        and (safe != '1' or flip.is_reliable)
    ]
    found.sort(key=SORTS.get(sort, SORTS['year'])[1], reverse=True)
    page = max(1, page)
    return render(
        request, 'parser.html', page='parser',
        games=games, app_id=app_id, explain=explain,
        is_collected=any(row['game'].app_id == app_id and row['game'].parsed_at for row in games),
        flips=found[(page - 1) * PAGE_SIZE:page * PAGE_SIZE],
        count=len(found), year_profit=sum(flip.item.trades_profit or 0 for flip in found), priced=len(priced), profitable=sum(bool(flip.item.sold) for flip in flips),
        sorts={value: label for value, (label, _) in SORTS.items()}, sort=sort,
        demands={value: label for value, (label, _) in DEMANDS.items()}, demand=demand,
        margins=MARGINS, margin=margin, safe=safe, query=q,
        newer=request.url.include_query_params(page=page - 1) if page > 1 else None,
        older=request.url.include_query_params(page=page + 1) if page * PAGE_SIZE < len(found) else None,
    )


@router.get('/parser/games')
def games_progress(request: Request, game: str = ''):
    """Только карточки игр: открытая страница спрашивает их сама, чтобы счётчик не стоял."""
    return render(request, 'parser_games.html', games=load_games(MarketItemService()), app_id=game)


@router.post('/parser/{app_id}/restart')
def restart_game(app_id: str):
    MarketItemService().restart(app_id)
    return RedirectResponse(f'/parser?game={app_id}', status_code=303)
