from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from domain.couriers import HAMMER
from services.courier import APP_ID, CourierService
from services.market_item import MarketItemService
from web.render import render

PAGE_SIZE = 100

router = APIRouter()


@router.get('/couriers')
def couriers_page(request: Request, q: str = '', all: str = '', page: int = 1):
    service = CourierService()
    deals = service.get_deals(MarketItemService().get_wallet())
    found = [
        deal for deal in deals
        if q.strip().lower() in f'{deal.lot.courier} {" ".join(deal.lot.gems)}'.lower()
        and (all or deal.full_profit > 0)
    ]
    checked, total = service.get_counts()
    page = max(1, page)
    return render(
        request, 'couriers.html', page='couriers', app_id=APP_ID, bought=service.get_bought(),
        deals=found[(page - 1) * PAGE_SIZE:page * PAGE_SIZE], count=len(found), lots=len(deals), checked=checked, total=total,
        hammer=deals[0].hammer if deals else 0, hammer_name=HAMMER, query=q, is_all=bool(all),
        newer=request.url.include_query_params(page=page - 1) if page > 1 else None,
        older=request.url.include_query_params(page=page + 1) if page * PAGE_SIZE < len(found) else None,
    )


@router.post('/couriers/bought/{listing_id}/delete')
def forget_bought(listing_id: str):
    CourierService().delete_bought(listing_id)
    return RedirectResponse('/couriers', status_code=303)
