from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel

from api.common import GAME_TITLES, PAGE_SIZE, ItemView, get_game_title, get_page
from api.flips import SORTS, FlipView, find
from bots.parser import get_note
from domain.couriers import HAMMER, CourierDeal
from domain.demand import HOT_SALES, WARM_SALES
from domain.flips import MIN_MARGIN, estimate
from domain.links import make_url
from domain.pricing import get_junk_price
from domain.sales import YEAR
from schemas.market_item import MarketGameRead, ParsedGameRead
from services.courier import APP_ID, CourierService
from services.market_item import MarketItemService
from services.settings import SettingsService

DEMANDS = {'any': 0, 'warm': WARM_SALES, 'hot': HOT_SALES}  # сколько раз в месяц предмет должны покупать

router = APIRouter()


class GameView(BaseModel):
    """Игра, предметы которой собирает парсер."""

    app_id: str
    title: str
    note: str  # если собираем не всю, то какую часть
    done: int
    total: int
    good: int  # сколько в ней предметов, которые окупаются
    parsed_at: datetime | None
    is_queued: bool
    is_current: bool  # с ней парсер работает сейчас или возьмётся за неё первой
    is_archived: bool  # собрана, но ничего стоящего в ней нет


class GemView(BaseModel):
    name: str
    url: str
    price: int
    sold_year: int


class CourierView(BaseModel):
    id: str
    item: ItemView
    price: int
    gems: list[GemView]
    profit: int  # если вынется только самый дорогой гем
    margin: float
    full_profit: int
    found_at: datetime


class BoughtCourierView(BaseModel):
    id: str
    item: ItemView
    price: int
    gems: list[str]
    bought_at: datetime


@router.get('/games')
def get_games() -> list[GameView]:
    """Игры из очереди и те, что собирали раньше."""
    service = MarketItemService()
    saved = {game.app_id: game for game in service.get_games()}
    settings = SettingsService().get_trade().parser
    queue = service.get_games_to_scan(settings)
    current, good = service.get_next_game(queue, settings.portion), service.count_good()
    titles = {game.app_id: game.title for game in (*service.get_market_games(), *saved.values()) if game.title} | GAME_TITLES
    return [
        GameView(
            app_id=app_id, title=titles.get(app_id) or get_game_title(app_id), note=get_note(app_id), done=game.next_start, total=game.total,
            good=good.get(app_id, 0), parsed_at=game.parsed_at, is_queued=app_id in queue,
            is_current=current is not None and app_id == current.app_id, is_archived=game.parsed_at is not None and not good.get(app_id),
        )
        for app_id in dict.fromkeys([*queue, *saved])
        if (game := saved.get(app_id) or ParsedGameRead(app_id=app_id))
    ]


@router.get('/market-games')
def get_market_games() -> list[MarketGameRead]:
    """Из чего выбирать, что собирать парсеру: все игры маркета, сначала самые большие."""
    return MarketItemService().get_market_games()


@router.post('/games/{app_id}/restart')
def restart_game(app_id: str):
    """Собрать цены игры заново."""
    MarketItemService().restart(app_id)
    return {'ok': True}


@router.get('/finds')
def get_finds(
    game: str = '', q: str = '', sort: str = 'year', demand: str = 'warm', margin: int = MIN_MARGIN, is_tested: bool = True,
    page: Annotated[int, Query(ge=1)] = 1,
):
    """Что выгодно купить. Без game — во всех играх сразу."""
    service = MarketItemService()
    junk, wallet = get_junk_price(service.get_market_minimum()), service.get_wallet()
    collected = {parsed.app_id for parsed in service.get_games() if parsed.parsed_at}
    items = [
        item for item in service.get_priced(game or None, is_tested=is_tested, min_sold=DEMANDS.get(demand, 0)) if item.sell_order > junk
        and not (item.app_id in collected and item.sold_checked_at < datetime.now(UTC) - YEAR)  # при новом сборе не встретился, цифры прежние
    ]
    flips = (estimate(item, wallet) for item in items)
    found = find([flip for flip in flips if flip.is_first and flip.margin >= max(margin, MIN_MARGIN)], q)  # не первой заявке не продают
    found.sort(key=SORTS.get(sort, SORTS['year']), reverse=True)
    return {
        'rows': [FlipView.of(flip) for flip in get_page(found, page)],
        'count': len(found),
        'page_size': PAGE_SIZE,
        'priced': service.count_priced(game or None),
        'year_profit': sum(flip.item.trades_profit or 0 for flip in found),
        'total': sum(flip.cost for flip in found),
    }


@router.get('/couriers')
def get_couriers(q: str = '', is_all: bool = False, page: Annotated[int, Query(ge=1)] = 1):
    """Необычные курьеры Dota 2, у которых гемы внутри стоят дороже самого лота."""
    service = CourierService()
    deals = service.get_deals(MarketItemService().get_wallet())
    text = q.strip().lower()
    found = [deal for deal in deals if text in f'{deal.lot.courier} {" ".join(deal.lot.gems)}'.lower() and (is_all or deal.profit > 0)]
    checked, total = service.get_counts()
    return {
        'rows': [view_courier(deal) for deal in get_page(found, page)],
        'count': len(found),
        'page_size': PAGE_SIZE,
        'lots': len(deals),
        'checked': checked,
        'total': total,
        'hammer': {'name': HAMMER, 'url': make_url(APP_ID, HAMMER), 'price': deals[0].hammer if deals else 0},
        'bought': [
            BoughtCourierView(
                id=row.listing_id, item=ItemView.of(APP_ID, row.courier, icon=row.icon), price=row.price, gems=row.gems, bought_at=row.bought_at,
            )
            for row in service.get_bought()
        ],
    }


@router.delete('/couriers/{listing_id}')
def forget_courier(listing_id: str):
    """Гемы вынули. Если курьер ещё в инвентаре, бот сможет его продать."""
    CourierService().delete_bought(listing_id)
    return {'ok': True}


def view_courier(deal: CourierDeal) -> CourierView:
    lot = deal.lot
    return CourierView(
        id=lot.listing_id, item=ItemView.of(APP_ID, lot.courier, icon=lot.icon, listing_id=lot.listing_id), price=lot.price,
        gems=[GemView(name=gem.name, url=make_url(APP_ID, gem.name), price=gem.price, sold_year=gem.sold_year) for gem in deal.gems],
        profit=deal.profit, margin=round(deal.margin, 1), full_profit=deal.full_profit, found_at=lot.found_at,
    )
