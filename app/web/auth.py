import time
from collections import defaultdict
from typing import Annotated
from zoneinfo import available_timezones

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from services.settings import MIN_PASSWORD_LENGTH, SettingsService, WeakPassword
from web.render import render

router = APIRouter()


class LoginGuard:
    """Не даёт подбирать пароль: после нескольких ошибок подряд адресу приходится ждать."""

    ATTEMPTS = 5
    PAUSE = 15 * 60

    def __init__(self) -> None:
        self._failures: dict[str, list[float]] = defaultdict(list)

    def is_blocked(self, ip: str) -> bool:
        recent = [moment for moment in self._failures.pop(ip, []) if time.monotonic() - moment < self.PAUSE]
        if recent:
            self._failures[ip] = recent
        return len(recent) >= self.ATTEMPTS

    def remember(self, ip: str) -> None:
        self._failures[ip].append(time.monotonic())

    def forget(self, ip: str) -> None:
        self._failures.pop(ip, None)


guard = LoginGuard()


def render_login(request: Request, error: str | None = None):
    context = {'is_new': not SettingsService().has_password(), 'min_length': MIN_PASSWORD_LENGTH, 'error': error}
    return render(request, 'login.html', status_code=400 if error else 200, is_public=request.app.state.is_public, **context)


@router.get('/login')
def login_page(request: Request):
    return render_login(request)


@router.post('/login')
def login(
    request: Request,
    password: Annotated[str, Form()] = '',
    repeat: Annotated[str, Form()] = '',
    timezone: Annotated[str, Form()] = '',
):
    """Самый первый вход задаёт пароль кабинета. Если кабинет виден из интернета, пароль задаётся только на сервере."""
    service, ip = SettingsService(), request.client.host
    if guard.is_blocked(ip):
        return render_login(request, 'Слишком много неверных паролей, попробуй через 15 минут')

    if service.has_password():
        if not service.check_password(password):
            guard.remember(ip)
            return render_login(request, 'Неверный пароль')
    elif request.app.state.is_public:
        return render_login(request, 'Сначала задай пароль на сервере')
    elif password != repeat:
        return render_login(request, 'Пароли не совпадают')
    else:
        try:
            service.set_password(password)
        except WeakPassword as error:
            return render_login(request, str(error))

    guard.forget(ip)
    if timezone in available_timezones():
        service.set_timezone(timezone)
    request.session['is_owner'] = True
    return RedirectResponse('/', status_code=303)


@router.post('/logout')
def logout(request: Request):
    request.session.clear()
    return RedirectResponse('/login', status_code=303)
