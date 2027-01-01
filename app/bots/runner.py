import logging
import time
from datetime import timedelta

from pydantic import ValidationError
from requests.exceptions import RequestException

from bots.canceler import CancelerBot
from bots.base import BaseBot
from bots.couriers import CourierBot
from bots.history import HistoryBot
from bots.parser import ParserBot
from bots.seller import SellerBot
from bots.sniper import SniperBot
from core.control import Stopper
from core.telegram import IMPORTANT
from domain.pricing import format_rub
from schemas.account import AccountRead
from schemas.settings import TradeSettings
from services.account import AccountService
from services.courier import CourierService
from services.deal import DealService
from services.ignored_item import IgnoredItemService
from services.inventory import InventoryService
from services.lot import LotService
from services.market_item import MarketItemService
from services.price import PriceService
from services.sniper_item import SniperItemService
from services.steam_auth import SteamAuthService
from steam.client import SteamClient
from steam.exceptions import (
    ApiException,
    ConfirmationExpected,
    InvalidCredentials,
    ProxyConnectionError,
    TooManyRequests,
)
from steam.limiter import RateLimiter

LOOP_PAUSE = 5 * 60
# Достаточно подождать. ValidationError — Steam ответил не так, как мы ждём
PASSING_ERRORS = (RequestException, ApiException, TooManyRequests, ConfirmationExpected, ValidationError)
EXPECTED_ERRORS = (*PASSING_ERRORS, InvalidCredentials, ProxyConnectionError)  # нужно входить заново

log = logging.getLogger('Бот')


def trade(account: AccountRead, settings: TradeSettings, stopper: Stopper, is_resumed: bool = False) -> None:
    """Входит в Steam и по кругу запускает включённых ботов, пока не остановят."""
    limiter = RateLimiter(settings.requests_per_minute, stopper.pause)
    steam, wallet = SteamAuthService().connect(account, limiter)
    log.info(
        'Всё запущено: вошёл в Steam, баланс %s, дешевле %s маркет не продаёт',
        format_rub(wallet.balance), format_rub(wallet.lowest_price), extra=IMPORTANT,
    )

    prices = PriceService(steam, timedelta(minutes=settings.price_lifetime))
    helpers = []  # работают между кругами продажи, первый — важнее
    if settings.parser.couriers:
        helpers.append(CourierBot(steam, prices, MarketItemService(), CourierService(), settings.parser))
    if settings.parser.is_on:
        helpers.append(ParserBot(steam, wallet, prices, MarketItemService(), settings.parser))
    bots: list[BaseBot] = [HistoryBot(account.id, steam, DealService(), AccountService())]
    if settings.seller.is_on:
        inventories = InventoryService(account.id, steam, stopper, timedelta(minutes=settings.inventory_lifetime))
        bots.append(SellerBot(account.id, steam, wallet, inventories, prices, IgnoredItemService(), LotService(), settings.seller))
    if settings.sniper.is_on:
        bots.append(SniperBot(steam, wallet, SniperItemService(), settings.sniper))
    if len(bots) == 1:
        log.warning('И продажа, и покупка выключены. Включить их можно на странице «Торговля»')

    if settings.cancel_all_on_start and not is_resumed:
        CancelerBot(steam).process()

    next_round = 0.0
    while True:
        if time.monotonic() >= next_round:
            for bot in bots:
                is_finished = run(bot, steam)
            # Прерванную продажу повторяем скоро. Сбой в истории сделок не в счёт: она в списке раньше продавца
            next_round = time.monotonic() + (settings.sell_every * 60 if is_finished else LOOP_PAUSE)
        # Запросы к Steam у всех общие, поэтому между кругами продажи всё время достаётся помощникам
        helper = next((bot for bot in helpers if bot.has_work()), None)
        if not (helper and run(helper, steam)):
            stopper.pause(LOOP_PAUSE)
            next_round = 0.0  # и после сбоя первым идёт продавец


def run(bot: BaseBot, steam: SteamClient) -> bool:
    """Один проход бота. False — прервался из-за сбоя, продолжит в следующий раз."""
    try:
        bot.process()
    except PASSING_ERRORS as error:
        bot.log.warning('Прервался, продолжу позже: %s', explain(error))
        # После 429 молчим. Если умер и вход, это покажет первый же запрос после паузы
        if not isinstance(error, TooManyRequests) and not steam.is_session_alive():
            raise InvalidCredentials('Вход больше не действует') from None
        return False
    except (InvalidCredentials, ProxyConnectionError):
        raise
    except Exception:  # сломался один бот, остальные ни при чём
        bot.log.exception('Сбой, попробую в следующий раз')
        return False
    return True


def explain(error: Exception) -> str:
    """Текст ошибок сети содержит адреса с ключами, поэтому называем только вид ошибки."""
    if isinstance(error, RequestException):
        return 'Нет связи со Steam'
    if isinstance(error, ValidationError):
        fields = ', '.join('.'.join(map(str, item['loc'])) for item in error.errors()[:3])
        return f'Steam ответил не по форме: {error.title}, {fields}'
    text = str(error)
    return text[:1].upper() + text[1:]
