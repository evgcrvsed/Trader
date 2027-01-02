from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel

from api.common import ItemView
from api.deals import load_trades
from core.language import tr
from domain.demand import Demand, get_lot_demand
from schemas.lot import LotRead
from services.courier import APP_ID as COURIERS_APP
from services.courier import CourierService
from services.ignored_item import IgnoredItemService
from services.lot import LotService

router = APIRouter()


class LotView(BaseModel):
    """Одинаковые лоты по одной цене показываем вместе."""

    id: str
    item: ItemView
    details: str
    count: int
    price: int
    income: int
    bought_for: int | None  # None — выпало само или куплено давно
    demand: Demand | None  # None — заявок на такой предмет ещё не видели
    best_order: int | None
    orders_count: int | None
    waiting: int  # сколько из них ещё не подтверждены в Steam Guard
    listed_at: datetime


class SkippedView(BaseModel):
    """Предмет, который бот пока не продаёт: он стоит почти минимум маркета."""

    id: int
    item: ItemView
    price: int | None
    until: datetime
    has_gems: bool  # курьер, купленный ради гемов: продавать рано, сначала их вынимают


def group_same(lots: list[LotRead]) -> list[LotView]:
    costs = {trade.lot.listing_id: trade.purchase.money for trade in load_trades(lots) if trade.lot}
    groups: dict[tuple, list[LotRead]] = {}
    for lot in lots:
        groups.setdefault((lot.account_id, lot.app_id, lot.name, lot.price), []).append(lot)
    return [
        LotView(
            id=same[0].listing_id,
            item=ItemView.of(same[0].app_id, same[0].name, same[0].title, same[0].kind, same[0].icon),
            details=same[0].details,
            count=len(same),
            price=same[0].price,
            income=same[0].seller_price,
            bought_for=costs.get(same[0].listing_id),
            demand=get_lot_demand(same[0]),
            best_order=same[0].best_order,
            orders_count=same[0].orders_count,
            waiting=sum(lot.is_waiting for lot in same),
            listed_at=max(lot.listed_at for lot in same),
        )
        for same in groups.values()
    ]


@router.get('/lots')
def get_lots():
    return group_same(LotService().get_all())


@router.get('/skipped')
def get_skipped() -> list[SkippedView]:
    couriers = {row.courier for row in CourierService().get_bought()}
    return [
        SkippedView(
            id=row.id, item=ItemView.of(row.app_id, row.market_hash_name, row.title, tr(row.kind), row.icon),
            price=row.price, until=row.until,
            has_gems=row.app_id == COURIERS_APP and row.market_hash_name in couriers,
        )
        for row in IgnoredItemService().get_active()
    ]


@router.delete('/skipped/{item_id}')
def return_skipped(item_id: int):
    """Бот проверит предмет в ближайшем круге продажи."""
    IgnoredItemService().delete(item_id)
    return {'ok': True}
