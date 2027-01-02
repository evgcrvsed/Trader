import logging
import time
from datetime import datetime
from math import ceil
from typing import Annotated, Self

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel
from requests.exceptions import RequestException

from api.common import CurrentAccount, Farm, Trading
from bots.runner import EXPECTED_ERRORS, NAME, explain
from core.language import tr
from core.live import live
from core.logger import set_telegram
from schemas.account import AccountCreate, AccountRead, AccountTransfer, AccountUpdate
from services.account import AccountService, LoginTaken
from services.order import OrderService
from services.proxy import ProxyService
from services.settings import SettingsService
from services.steam_auth import SteamAuthService
from services.trading import AlreadyTrading
from steam.client import SteamClient
from steam.exceptions import ApiException, InvalidCredentials, ProxyConnectionError, TooManyRequests
from steam.limiter import RateLimiter
from steam.models import ConfirmationType
from steam.session import DEFAULT_PER_MINUTE

log = logging.getLogger('Кабинет')
router = APIRouter(prefix='/accounts')


class AccountView(BaseModel):
    """Аккаунт без паролей и ключей: они из кабинета не выходят."""

    id: int
    login: str
    steam_id: str
    is_logged_in: bool
    nickname: str
    avatar: str
    balance: int | None
    checked_at: datetime | None
    proxy: str  # '' — без прокси, auto — любой рабочий, иначе номер
    proxy_label: str | None
    direct_fallback: bool
    is_trading: bool
    standing_orders: int

    @classmethod
    def of(cls, account: AccountRead) -> Self:
        labels = {proxy.id: proxy.label for proxy in ProxyService().get_all()}
        return cls(
            **account.model_dump(
                include={'id', 'login', 'steam_id', 'nickname', 'avatar', 'balance', 'checked_at', 'direct_fallback', 'is_trading'},
            ),
            is_logged_in=account.cookies is not None,
            proxy='auto' if account.auto_proxy else str(account.proxy_id or ''),
            proxy_label=labels.get(account.proxy_id),
            standing_orders=len(OrderService(account.id).get_standing()),
        )


def connect(account: AccountRead) -> SteamClient:
    """Входит в Steam, а причину неудачи объясняет словами."""
    limiter = RateLimiter(DEFAULT_PER_MINUTE)
    if limiter.is_quiet:  # иначе кнопка крутилась бы до конца этой паузы
        minutes = ceil((limiter.ready_at - time.monotonic()) / 60)
        raise HTTPException(503, tr('Steam просит не частить, попробуй через %d мин', minutes))
    try:
        client, _ = SteamAuthService().connect(account)
        return client
    except (ProxyConnectionError, InvalidCredentials, TooManyRequests) as error:
        reason = str(error)
    except ApiException:
        reason = tr('Steam не принял логин и пароль или просит подождать')
    except RequestException:
        reason = tr('нет связи со Steam')
    except Exception as error:
        log.exception('%s: вход не удался', account.login)
        reason = tr('неожиданный ответ Steam (%s), подробности в журнале', type(error).__name__)
    log.warning('%s: вход не удался, %s', account.login, reason)
    raise HTTPException(502, reason[0].upper() + reason[1:])


@router.get('')
def get_accounts() -> list[AccountView]:
    return [AccountView.of(account) for account in AccountService().get_all()]


@router.post('')
def create_account(form: AccountCreate):
    try:
        account_id = AccountService().create(form)
    except LoginTaken:
        raise HTTPException(409, tr('Такой аккаунт здесь уже есть')) from None
    return AccountView.of(AccountService().get(account_id))


@router.put('/{account_id}')
def update_account(account: CurrentAccount, form: AccountUpdate, trading: Trading, farm: Farm):
    """Пустой пароль или ключ значит «оставить прежний»."""
    if form.proxy_id and ProxyService().get(form.proxy_id) is None:
        raise HTTPException(400, tr('Этого прокси уже нет в списке'))
    try:
        AccountService().update(account.id, form)
    except LoginTaken:
        raise HTTPException(409, tr('Такой аккаунт здесь уже есть')) from None
    if trading.account_id == account.id:
        trading.apply_settings(NAME)
        farm.wake()
    return AccountView.of(AccountService().get(account.id))


@router.delete('/{account_id}')
def delete_account(account: CurrentAccount, trading: Trading):
    if trading.is_running and trading.account_id == account.id:
        trading.stop()
    AccountService().delete(account.id)
    return {'ok': True}


@router.post('/import')
def import_account(transfer: AccountTransfer):
    """Файл переноса из кабинета на другом компьютере."""
    try:
        AccountService().create(transfer.account)
    except LoginTaken:
        raise HTTPException(409, tr('Такой аккаунт здесь уже есть')) from None
    settings, here = transfer.settings, SettingsService().get_trade()
    # Тратить деньги и выбивать карточки на новом месте разрешают заново
    settings.buyer, settings.cards = here.buyer, here.cards
    settings.parser.couriers_buy, settings.bargains.buy = here.parser.couriers_buy, here.bargains.buy
    SettingsService().save_trade(settings)
    if transfer.telegram:
        SettingsService().save_telegram(transfer.telegram)
        set_telegram(transfer.telegram)
    log.info('%s: аккаунт перенесён из файла', transfer.account.login)
    return {'ok': True}


@router.post('/{account_id}/export')
def export_account(request: Request, account: CurrentAccount):
    """Файл переноса на сервер. В нём пароль и ключи, поэтому из интернета его не отдаём."""
    if request.app.state.is_public:
        raise HTTPException(404, tr('Файл переноса можно скачать только в кабинете на своём компьютере'))
    secrets = AccountCreate(**account.model_dump(include={'login', 'password', 'shared_secret', 'identity_secret', 'steam_id'}))
    settings = SettingsService()
    transfer = AccountTransfer(account=secrets, settings=settings.get_trade(), telegram=settings.get_telegram())
    headers = {'Content-Disposition': f'attachment; filename="asfextended-{account.login}.json"'}
    return Response(transfer.model_dump_json(indent=2), media_type='application/json', headers=headers)


@router.get('/{account_id}/code')
def get_guard_code(account: CurrentAccount):
    code, seconds_left = AccountService.get_guard_code(account)
    return {'code': code, 'seconds_left': seconds_left}


@router.put('/{account_id}/trading')
def switch_trading(account: CurrentAccount, trading: Trading, farm: Farm, is_on: Annotated[bool, Body(embed=True)]):
    if is_on:
        try:
            trading.start(account.id)
        except AlreadyTrading:
            raise HTTPException(409, tr('Бот уже работает, сначала останови его')) from None
    elif trading.account_id == account.id:
        trading.stop()
    farm.wake()
    return {'is_on': trading.is_running}


@router.post('/{account_id}/login')
def check_login(account: CurrentAccount, trading: Trading, farm: Farm):
    connect(account)
    if live.step and live.step.cause == 'login':  # бот ещё отдыхает после отказа, а вход уже в порядке
        trading.apply_settings(NAME)
    farm.wake()
    return AccountView.of(AccountService().get(account.id))


@router.get('/{account_id}/confirmations')
def get_confirmations(account: CurrentAccount):
    client = connect(account)
    try:
        return [
            {
                'id': row.data_confid, 'title': row.headline or tr('Подтверждение'), 'text': row.summary,
                'is_trade': row.type == ConfirmationType.TRADE,  # обмен назад не вернуть
            }
            for row in client.confirmations.get_all()
        ]
    except EXPECTED_ERRORS as error:
        raise HTTPException(502, explain(error)) from error


@router.post('/{account_id}/confirmations/{confirmation_id}')
def answer_confirmation(account: CurrentAccount, confirmation_id: str, accept: Annotated[bool, Body(embed=True)]):
    client = connect(account)
    try:
        confirmation = next((item for item in client.confirmations.get_all() if item.data_confid == confirmation_id), None)
        is_accepted = confirmation is not None and client.confirmations.answer(confirmation, accept)
    except EXPECTED_ERRORS as error:
        raise HTTPException(502, explain(error)) from error
    if confirmation is None:
        raise HTTPException(404, tr('Этого подтверждения уже нет'))
    if not is_accepted:
        raise HTTPException(502, tr('Steam не принял ответ'))
    log.info('%s: подтвердил «%s»' if accept else '%s: отклонил «%s»', account.login, confirmation.headline)
    return {'ok': True}
