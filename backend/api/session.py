import time
from collections import defaultdict
from zoneinfo import available_timezones

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from core.language import Language, get_language
from services.settings import MIN_PASSWORD_LENGTH, SettingsService, WeakPassword

router = APIRouter(prefix='/session')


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


class Login(BaseModel):
    password: str
    timezone: str = ''
    language: Language | None = None


def is_owner(request: Request) -> bool:
    """Вошёл ли хозяин. Сменили пароль — прежние входы больше не годятся."""
    if not request.session.get('is_owner'):
        return False
    key = SettingsService().get_password_key()
    return request.session.setdefault('key', key) == key  # у входа, сделанного до обновления, отпечатка ещё нет


@router.get('')
def get_session(request: Request):
    return {
        'is_owner': is_owner(request),
        'is_new': not SettingsService().has_password(),
        'is_public': request.app.state.is_public,
        'min_length': MIN_PASSWORD_LENGTH,
        'language': get_language(),
    }


@router.post('')
def log_in(request: Request, login: Login):
    """Самый первый вход задаёт пароль кабинета. Если кабинет виден из интернета, пароль задаётся только на сервере.

    Язык вошедшего ещё неизвестен, поэтому ошибки тут — коды, а слова к ним подбирает интерфейс.
    """
    service, ip = SettingsService(), request.client.host
    if guard.is_blocked(ip):
        raise HTTPException(429, 'wait')

    if service.has_password():
        guard.remember(ip)  # до проверки: она небыстрая, и много попыток разом проскочили бы
        if not service.check_password(login.password):
            raise HTTPException(400, 'wrong')
    elif request.app.state.is_public:
        raise HTTPException(400, 'server')
    else:
        try:
            service.set_password(login.password)
        except WeakPassword:
            raise HTTPException(400, 'short') from None

    guard.forget(ip)
    if login.timezone in available_timezones():
        service.set_timezone(login.timezone)
    if login.language:
        service.set_language(login.language)
    request.session.update(is_owner=True, key=service.get_password_key())
    return get_session(request)


@router.delete('')
def log_out(request: Request):
    request.session.clear()
    return get_session(request)
