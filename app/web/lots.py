from fastapi import APIRouter, Request

from domain.links import make_url
from domain.demand import Demand, get_demand
from schemas.lot import LotRead
from services.lot import LotService
from steam.models import GameOptions
from web.render import render

router = APIRouter()


def get_game_title(app_id: str) -> str:
    """Лот мог выставить сам владелец, поэтому игра может быть и незнакомой боту."""
    titles = {game.app_id: game.title for game in GameOptions.all()}
    return titles.get(app_id, f'Игра {app_id}')


def group_same(lots: list[LotRead]) -> list[dict]:
    """Одинаковые лоты по одной цене показываем одной карточкой."""
    groups: dict[tuple, list[LotRead]] = {}
    for lot in lots:
        groups.setdefault((lot.account_id, lot.app_id, lot.name, lot.price), []).append(lot)
    return [
        {
            'lot': same[0],
            'count': len(same),
            'is_waiting': any(lot.is_waiting for lot in same),
            'listed_at': max(lot.listed_at for lot in same),
            'game': get_game_title(same[0].app_id),
            'demand': get_demand(same[0].price, same[0].best_order, same[0].orders_count),
            'url': make_url(same[0].app_id, same[0].name),
        }
        for same in groups.values()
    ]


@router.get('/lots')
def lots_page(request: Request):
    lots = LotService().get_all()
    return render(
        request, 'lots.html', page='lots',
        groups=group_same(lots),
        games=sorted({get_game_title(lot.app_id) for lot in lots}),
        count=len(lots),
        waiting=sum(lot.is_waiting for lot in lots),
        price=sum(lot.price for lot in lots),
        income=sum(lot.seller_price for lot in lots),
        hot_income=sum(lot.seller_price for lot in lots if get_demand(lot.price, lot.best_order, lot.orders_count) == Demand.HOT),
        demands=list(Demand),
    )
