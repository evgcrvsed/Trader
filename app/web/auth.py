import time
from typing import Annotated
from zoneinfo import available_timezones

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from services.settings import SettingsService
from web.render import render

MIN_PASSWORD_LENGTH = 8

router = APIRouter()


@router.get('/login')
def login_page(request: Request):
    return render(request, 'login.html', is_new=not SettingsService().has_password())


@router.post('/login')
def login(
    request: Request,
    password: Annotated[str, Form()] = '',
    repeat: Annotated[str, Form()] = '',
    timezone: Annotated[str, Form()] = '',
):
    """Самый первый вход задаёт пароль кабинета."""
    service = SettingsService()
    is_new = not service.has_password()

    error = None
    if is_new and len(password) < MIN_PASSWORD_LENGTH:
        error = f'Пароль должен быть не короче {MIN_PASSWORD_LENGTH} символов'
    elif is_new and password != repeat:
        error = 'Пароли не совпадают'
    elif not is_new and not service.check_password(password):
        time.sleep(1)
        error = 'Неверный пароль'
    if error:
        return render(request, 'login.html', status_code=400, is_new=is_new, error=error)

    if is_new:
        service.set_password(password)
    if timezone in available_timezones():
        service.set_timezone(timezone)
    request.session['is_owner'] = True
    return RedirectResponse('/', status_code=303)


@router.post('/logout')
def logout(request: Request):
    request.session.clear()
    return RedirectResponse('/login', status_code=303)
