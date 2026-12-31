from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from services.ignored_item import IgnoredItemService
from web.render import render

router = APIRouter()


@router.get('/ignored')
def ignored_page(request: Request):
    return render(request, 'ignored.html', page='ignored', items=IgnoredItemService().get_active())


@router.post('/ignored/{item_id}/delete')
def forget_item(item_id: int):
    IgnoredItemService().delete(item_id)
    return RedirectResponse('/ignored', status_code=303)
