import logging
from datetime import timedelta

from requests.exceptions import RequestException

from bots.canceler import CancelerBot
from bots.history import HistoryBot
from bots.seller import SellerBot
from bots.sniper import SniperBot
from core.control import Stopper
from domain.pricing import format_rub
from schemas.account import AccountRead
from schemas.settings import TradeSettings
from services.account import AccountService
from services.deal import DealService
from services.ignored_item import IgnoredItemService
from services.inventory import InventoryService
from services.lot import LotService
from services.price import PriceService
from services.sniper_item import SniperItemService
from services.steam_auth import SteamAuthService
from steam.exceptions import (
    ApiException,
    ConfirmationExpected,
    InvalidCredentials,
    ProxyConnectionError,
    TooManyRequests,
)
from steam.limiter import RateLimiter

LOOP_PAUSE = 5 * 60
PASSING_ERRORS = (RequestException, ApiException, TooManyRequests, ConfirmationExpected)  # достаточно подождать
EXPECTED_ERRORS = (*PASSING_ERRORS, InvalidCredentials, ProxyConnectionError)  # нужно входить заново

log = logging.getLogger('Бот')


def trade(account: AccountRead, settings: TradeSettings, stopper: Stopper, is_resumed: bool = False) -> None:
    """Входит в Steam и по кругу запускает включённых ботов, пока не остановят."""
    limiter = RateLimiter(settings.requests_per_minute, stopper.pause)
    steam, wallet = SteamAuthService().connect(account, limiter)
    log.info('Вошёл в Steam, баланс %s, дешевле %s маркет не продаёт', format_rub(wallet.balance), format_rub(wallet.lowest_price))

    bots = [HistoryBot(account.id, steam, DealService(), AccountService())]
    if settings.seller.is_on:
        inventories = InventoryService(account.id, steam, stopper, timedelta(minutes=settings.inventory_lifetime))
        prices = PriceService(steam, timedelta(minutes=settings.price_lifetime))
        bots.append(SellerBot(account.id, steam, wallet, inventories, prices, IgnoredItemService(), LotService(), settings.seller))
    if settings.sniper.is_on:
        bots.append(SniperBot(steam, wallet, SniperItemService(), settings.sniper))
    if len(bots) == 1:
        log.warning('И продажа, и покупка выключены. Включить их можно на странице «Торговля»')

    if settings.cancel_all_on_start and not is_resumed:
        CancelerBot(steam).process()

    while True:
        for bot in bots:
            try:
                bot.process()
            except PASSING_ERRORS as error:
                bot.log.warning('Прервался, продолжу позже: %s', explain(error))
                if not steam.is_session_alive():
                    raise InvalidCredentials('Вход больше не действует') from None
        stopper.pause(LOOP_PAUSE)


def explain(error: Exception) -> str:
    """Текст ошибок сети содержит адреса с ключами, поэтому называем только вид ошибки."""
    text = 'нет связи со Steam' if isinstance(error, RequestException) else str(error)
    return text[:1].upper() + text[1:]
