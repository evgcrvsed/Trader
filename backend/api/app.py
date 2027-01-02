import hashlib
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from api import accounts, bargains, buying, cards, deals, finds, home, journal, live, selling, service, session, settings
from api.common import explain_errors
from core.config import CabinetSettings
from core.crypto import derive_key
from core.language import tr
from services.farming import CardManager
from services.proxy import ProxyWatch
from services.trading import TradingManager

FRONT_DIR = Path(__file__).resolve().parent.parent / 'static'  # сюда Docker кладёт собранный интерфейс из папки frontend
PICTURES = ('icon.svg', 'dust.svg')
SESSION_LIFETIME = 30 * 24 * 60 * 60
SECURITY_HEADERS = {
    'Content-Security-Policy': (
        "default-src 'self'; img-src 'self' https://*.steamstatic.com; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    ),
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'same-origin',
}


async def protect(request: Request, call_next):
    """Данные отдаёт только вошедшему и не принимает изменения с чужих страниц."""
    origin = request.headers.get('origin')
    if request.method != 'GET' and origin and urlsplit(origin).netloc != request.headers.get('host'):
        return PlainTextResponse(tr('Запрос с чужой страницы отклонён'), status_code=403)

    path = request.url.path
    is_open = not path.startswith('/api/') or path == '/api/session'
    if not is_open and not session.is_owner(request):
        return JSONResponse({'detail': tr('Нужно войти')}, status_code=401)

    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    # Имя файла в assets меняется вместе с содержимым, поэтому его можно хранить долго
    is_asset = path.startswith('/assets/') and response.status_code == 200
    response.headers['Cache-Control'] = 'public, max-age=31536000, immutable' if is_asset else 'no-store'
    return response


async def explain_invalid(request: Request, error: RequestValidationError) -> JSONResponse:
    return JSONResponse({'detail': tr('Проверь отмеченные поля'), 'fields': explain_errors(error.errors())}, status_code=422)


def get_version() -> str:
    """Меняется вместе с собранным интерфейсом: так вкладка, открытая до обновления, узнаёт, что устарела."""
    index = FRONT_DIR / 'index.html'
    return hashlib.sha256(index.read_bytes()).hexdigest()[:12] if index.exists() else ''


def create_app(trading: TradingManager, farm: CardManager, proxies: ProxyWatch, config: CabinetSettings) -> FastAPI:
    app = FastAPI(title='ASFExtended', docs_url=None, redoc_url=None, openapi_url=None)
    app.state.trading = trading
    app.state.cards = farm
    app.state.proxies = proxies
    app.state.is_public = config.is_public
    app.state.version = get_version()

    api = APIRouter(prefix='/api')
    for part in (session, live, home, selling, buying, deals, finds, cards, bargains, settings, accounts, service, journal):
        api.include_router(part.router)
    app.include_router(api)
    app.add_exception_handler(RequestValidationError, explain_invalid)
    app.mount('/assets', StaticFiles(directory=FRONT_DIR / 'assets', check_dir=False), name='assets')

    @app.get('/{path:path}')
    def open_page(path: str):
        """Адреса страниц разбирает сам интерфейс, поэтому на любой отдаём один и тот же файл. Кроме картинок рядом с ним."""
        if path.startswith('api/'):
            return JSONResponse({'detail': tr('Такого запроса нет')}, status_code=404)
        file = FRONT_DIR / (path if path in PICTURES else 'index.html')
        if not file.exists():
            return PlainTextResponse(tr('Интерфейс не собран. Запусти: docker compose up -d --build'), status_code=503)
        return FileResponse(file)

    app.middleware('http')(protect)
    app.add_middleware(
        SessionMiddleware, secret_key=derive_key('cabinet'), max_age=SESSION_LIFETIME, https_only=config.is_public,
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=config.allowed_hosts)
    app.add_middleware(GZipMiddleware)  # главная спрашивает о новостях раз в полторы секунды, а открывают её и с телефона
    return app
