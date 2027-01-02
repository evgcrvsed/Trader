import logging
from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from pydantic import ValidationError
from requests.exceptions import RequestException

from bots.runner import EXPECTED_ERRORS, explain
from core.logger import set_telegram
from domain.pricing import format_rub
from schemas.account import AccountCreate, AccountRead, AccountTransfer, AccountUpdate
from services.account import AccountService, LoginTaken
from services.order import OrderService
from services.proxy import ProxyService
from services.settings import SettingsService
from services.steam_auth import SteamAuthService
from services.trading import AlreadyTrading, TradingManager
from steam.client import SteamClient
from steam.exceptions import ApiException, InvalidCredentials, ProxyConnectionError, TooManyRequests
from web.render import explain_errors, render

log = logging.getLogger('Кабинет')
router = APIRouter()


def get_account(account_id: int) -> AccountRead:
    account = AccountService().get(account_id)
    if account is None:
        raise HTTPException(404, 'Такого аккаунта нет')
    return account


CurrentAccount = Annotated[AccountRead, Depends(get_account)]


def connect(account: AccountRead) -> SteamClient:
    """Входит в Steam, а причину неудачи объясняет словами."""
    try:
        client, _ = SteamAuthService().connect(account)
        return client
    except ProxyConnectionError as error:
        reason = str(error)
    except InvalidCredentials as error:
        reason = str(error)
    except TooManyRequests as error:
        reason = str(error)
    except ApiException:
        reason = 'Steam не принял логин и пароль или просит подождать'
    except RequestException:
        reason = 'нет связи со Steam'
    except Exception as error:
        log.exception('%s: вход не удался', account.login)
        reason = f'неожиданный ответ Steam ({type(error).__name__}), подробности в логах'
    log.warning('%s: вход не удался, %s', account.login, reason)
    raise HTTPException(502, reason[0].upper() + reason[1:])


def get_trading(request: Request) -> TradingManager:
    return request.app.state.trading


Trading = Annotated[TradingManager, Depends(get_trading)]


# Страницы

@router.get('/')
def accounts_page(request: Request):
    labels = {proxy.id: proxy.label for proxy in ProxyService().get_all()}
    return render(request, 'accounts.html', page='accounts', accounts=AccountService().get_all(), proxy_labels=labels)


@router.get('/accounts/new')
def new_account_page(request: Request):
    values = {'proxy': 'auto' if ProxyService().get_all() else ''}
    return render_form(request, None, values, errors={})


@router.post('/accounts/new')
async def create_account(request: Request):
    return await save_account(request, None)


@router.get('/accounts/{account_id}')
def account_page(request: Request, account: CurrentAccount):
    proxy = 'auto' if account.auto_proxy else str(account.proxy_id or '')
    values = {'login': account.login, 'steam_id': account.steam_id, 'proxy': proxy, 'direct_fallback': account.direct_fallback}
    return render_form(request, account, values, errors={})


@router.post('/accounts/{account_id}')
async def update_account(request: Request, account: CurrentAccount):
    return await save_account(request, account)


def render_form(request: Request, account: AccountRead | None, values: dict, errors: dict):
    standing = len(OrderService(account.id).get_standing()) if account else 0
    context = {'account': account, 'values': values, 'errors': errors, 'proxies': ProxyService().get_all(), 'standing': standing}
    return render(request, 'account_form.html', status_code=400 if errors else 200, page='accounts', **context)


async def save_account(request: Request, account: AccountRead | None):
    form = {name: value for name, value in (await request.form()).items() if isinstance(value, str)}
    filled = {name: value for name, value in form.items() if value.strip()}
    try:
        if account:
            AccountService().update(account.id, AccountUpdate.model_validate(filled))
        else:
            AccountService().create(AccountCreate.model_validate(filled))
    except ValidationError as error:
        errors = explain_errors(error)
    except LoginTaken:
        errors = {'login': 'такой аккаунт уже есть'}
    else:
        return RedirectResponse('/', status_code=303)

    values = {name: form.get(name, '') for name in ('login', 'steam_id', 'proxy', 'direct_fallback')}
    return render_form(request, account, values, errors)


@router.post('/accounts/{account_id}/delete')
def delete_account(account: CurrentAccount, trading: Trading):
    if trading.is_running and trading.account_id == account.id:
        trading.stop()
    AccountService().delete(account.id)
    return RedirectResponse('/', status_code=303)


@router.post('/accounts/{account_id}/export')
def export_account(request: Request, account: CurrentAccount):
    """Файл переноса на сервер. В нём пароль и ключи, поэтому из интернета его не отдаём."""
    if request.app.state.is_public:
        raise HTTPException(404, 'Файл переноса можно скачать только в кабинете на своём компьютере')
    secrets = AccountCreate(**account.model_dump(include={'login', 'password', 'shared_secret', 'identity_secret', 'steam_id'}))
    settings = SettingsService()
    transfer = AccountTransfer(account=secrets, settings=settings.get_trade(), telegram=settings.get_telegram())
    headers = {'Content-Disposition': f'attachment; filename="trader-{account.login}.json"'}
    return Response(transfer.model_dump_json(indent=2), media_type='application/json', headers=headers)


@router.get('/accounts/{account_id}/confirmations')
def confirmations_page(request: Request, account: CurrentAccount):
    return render(request, 'confirmations.html', page='accounts', account=account)


# Запросы со страниц

@router.post('/api/accounts/import')
def import_account(transfer: AccountTransfer):
    try:
        AccountService().create(transfer.account)
    except LoginTaken:
        raise HTTPException(409, 'Такой аккаунт здесь уже есть') from None
    settings, here = transfer.settings, SettingsService().get_trade()
    # Тратить деньги и выбивать карточки на новом месте разрешают заново
    settings.buyer, settings.parser.couriers_buy, settings.cards = here.buyer, here.parser.couriers_buy, here.cards
    SettingsService().save_trade(settings)
    if transfer.telegram:
        SettingsService().save_telegram(transfer.telegram)
        set_telegram(transfer.telegram)
    log.info('%s: аккаунт перенесён из файла', transfer.account.login)
    return {'ok': True}


@router.get('/api/accounts/{account_id}/code')
def guard_code(account: CurrentAccount):
    code, seconds_left = AccountService.get_guard_code(account)
    return {'code': code, 'seconds_left': seconds_left}


@router.get('/api/trading')
def trading_state(trading: Trading):
    return {'account_id': trading.account_id if trading.is_running else None, 'activity': trading.activity}


@router.post('/api/accounts/{account_id}/trading')
def switch_trading(account: CurrentAccount, trading: Trading, is_on: Annotated[bool, Body(embed=True)]):
    if is_on:
        try:
            trading.start(account.id)
        except AlreadyTrading:
            raise HTTPException(409, 'Торговля уже идёт, сначала останови её') from None
    elif trading.account_id == account.id:
        trading.stop()
    return trading_state(trading)


@router.post('/api/accounts/{account_id}/login')
def check_login(account: CurrentAccount):
    connect(account)
    return {'balance': format_rub(AccountService().get(account.id).balance)}


@router.get('/api/accounts/{account_id}/confirmations')
def get_confirmations(account: CurrentAccount):
    client = connect(account)
    try:
        return [confirmation._asdict() for confirmation in client.confirmations.get_all()]
    except EXPECTED_ERRORS as error:
        raise HTTPException(502, explain(error)) from error


@router.post('/api/accounts/{account_id}/confirmations/{confirmation_id}')
def answer_confirmation(account: CurrentAccount, confirmation_id: str, accept: Annotated[bool, Body(embed=True)]):
    client = connect(account)
    try:
        confirmation = next((item for item in client.confirmations.get_all() if item.data_confid == confirmation_id), None)
        is_accepted = confirmation is not None and client.confirmations.answer(confirmation, accept)
    except EXPECTED_ERRORS as error:
        raise HTTPException(502, explain(error)) from error
    if confirmation is None:
        raise HTTPException(404, 'Этого подтверждения уже нет')
    if not is_accepted:
        raise HTTPException(502, 'Steam не принял ответ')
    log.info('%s: %s «%s»', account.login, 'подтвердил' if accept else 'отклонил', confirmation.headline)
    return {'ok': True}
