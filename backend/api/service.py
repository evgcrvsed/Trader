"""Прокси и Telegram."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ValidationError

from api.common import Trading, Watch, pick_account
from bots.runner import NAME
from core.language import tr
from core.logger import set_telegram
from core.telegram import TelegramError, send
from schemas.telegram import TelegramSettings
from services.account import AccountService
from services.proxy import ProxyListError, ProxyService
from services.settings import SettingsService

router = APIRouter()


class ProxyList(BaseModel):
    text: str


class TelegramForm(BaseModel):
    token: str = ''
    chat_id: str


@router.get('/proxies')
def get_proxies():
    proxies = ProxyService().get_all()
    owners: dict[int, list[str]] = {}
    for account in AccountService().get_all():
        if account.proxy_id:
            owners.setdefault(account.proxy_id, []).append(account.login)
    return {
        'text': '\n'.join(proxy.as_line for proxy in proxies),
        'proxies': [
            {
                'id': proxy.id, 'label': proxy.label, 'is_working': proxy.is_working, 'latency': proxy.latency,
                'error': proxy.error and tr(proxy.error), 'checked_at': proxy.checked_at, 'owners': owners.get(proxy.id, []),
                'is_refused': proxy.refused_until is not None,
            }
            for proxy in proxies
        ],
    }


@router.put('/proxies')
def save_proxies(form: ProxyList, watch: Watch, trading: Trading):
    before = pick_account()
    try:
        ProxyService().save_list(form.text)
    except ProxyListError as error:
        raise HTTPException(400, str(error)) from None
    watch.wake()
    if before and before.proxy_id and pick_account().proxy_id is None:  # убрали прокси, через который ходит аккаунт
        trading.apply_settings(NAME)
    return get_proxies()


@router.post('/proxies/check')
def check_proxies(watch: Watch):
    """Проверить все заново. Ответы появляются в списке по мере готовности."""
    ProxyService().forget_checks()
    watch.wake()
    return get_proxies()


@router.get('/telegram')
def get_telegram():
    """Токен — секрет, поэтому наружу отдаём только номер чата."""
    settings = SettingsService().get_telegram()
    return {'chat_id': settings.chat_id if settings else None}


@router.put('/telegram')
def save_telegram(form: TelegramForm):
    """Сохраняет, только если пробное сообщение дошло. Пустой токен значит «оставить прежний»."""
    service = SettingsService()
    saved = service.get_telegram()
    try:
        settings = TelegramSettings(token=form.token or (saved.token if saved else ''), chat_id=form.chat_id)
        send(settings, tr('ASFExtended подключён. Сюда будут приходить продажи, запуск, остановка и ошибки.'))
    except ValidationError:
        raise HTTPException(400, tr('Проверь токен и номер чата: они не похожи на настоящие')) from None
    except TelegramError as error:
        raise HTTPException(400, str(error)) from None
    service.save_telegram(settings)
    set_telegram(settings)
    return get_telegram()


@router.delete('/telegram')
def forget_telegram():
    SettingsService().save_telegram(None)
    set_telegram(None)
    return get_telegram()
