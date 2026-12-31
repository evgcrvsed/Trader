from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import RedirectResponse

from services.account import AccountService
from services.proxy import ProxyListError, ProxyService
from web.render import render

router = APIRouter()


def render_page(request: Request, text: str | None = None, error: str | None = None):
    proxies = ProxyService().get_all()
    owners: dict[int, list[str]] = {}
    for account in AccountService().get_all():
        if account.proxy_id:
            owners.setdefault(account.proxy_id, []).append(account.login)
    if text is None:
        text = '\n'.join(proxy.as_line for proxy in proxies)
    context = {'page': 'proxies', 'proxies': proxies, 'owners': owners, 'text': text, 'error': error}
    return render(request, 'proxies.html', status_code=400 if error else 200, **context)


@router.get('/proxies')
def proxies_page(request: Request):
    return render_page(request)


@router.post('/proxies')
def save_proxies(request: Request, proxies: Annotated[str, Form()] = ''):
    try:
        ProxyService().save_list(proxies)
    except ProxyListError as error:
        return render_page(request, text=proxies, error=str(error))
    return RedirectResponse('/proxies', status_code=303)


@router.post('/api/proxies/{proxy_id}/check')
def check_proxy(proxy_id: int):
    service = ProxyService()
    proxy = service.get(proxy_id)
    if proxy is None:
        raise HTTPException(404, 'Этого прокси уже нет в списке')
    return service.check(proxy)
