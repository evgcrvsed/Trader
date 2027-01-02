from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from core.config import CabinetSettings
from core.crypto import derive_key
from services.farming import CardManager
from services.trading import TradingManager
from web import accounts, auth, cards, couriers, deals, ignored, logs, lots, orders, parser, proxies
from web import settings as settings_page
from web.render import WEB_DIR

SESSION_LIFETIME = 30 * 24 * 60 * 60
SECURITY_HEADERS = {
    'Content-Security-Policy': (
        "default-src 'self'; img-src 'self' https://community.akamai.steamstatic.com; "
        "form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    ),
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'same-origin',
    'Cache-Control': 'no-store',
}


async def protect(request: Request, call_next):
    """Пускает только вошедших и не принимает изменения с чужих страниц."""
    origin = request.headers.get('origin')
    if request.method != 'GET' and origin and urlsplit(origin).netloc != request.headers.get('host'):
        return PlainTextResponse('Запрос с чужой страницы отклонён', status_code=403)

    path = request.url.path
    if path != '/login' and not path.startswith('/static/') and not request.session.get('is_owner'):
        if path.startswith('/api/'):
            return JSONResponse({'detail': 'Нужно войти'}, status_code=401)
        return RedirectResponse('/login', status_code=303)

    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    return response


def create_app(trading: TradingManager, farm: CardManager, settings: CabinetSettings) -> FastAPI:
    app = FastAPI(title='Trader', docs_url=None, redoc_url=None, openapi_url=None)
    app.state.trading = trading
    app.state.cards = farm
    app.state.is_public = settings.is_public
    app.mount('/static', StaticFiles(directory=WEB_DIR / 'static'), name='static')
    for page in (auth, accounts, lots, deals, orders, ignored, parser, couriers, cards, proxies, settings_page, logs):
        app.include_router(page.router)

    app.middleware('http')(protect)
    app.add_middleware(
        SessionMiddleware, secret_key=derive_key('cabinet'), max_age=SESSION_LIFETIME, https_only=settings.is_public,
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)
    return app
