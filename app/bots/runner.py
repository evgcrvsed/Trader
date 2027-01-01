import logging
import time
from datetime import timedelta

from pydantic import ValidationError
from requests.exceptions import RequestException

from bots.base import BaseBot
from bots.buyer import BuyerBot
from bots.canceler import CancelerBot
from bots.couriers import CourierBot
from bots.history import HistoryBot
from bots.parser import ParserBot
from bots.seller import SellerBot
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
from services.order import OrderService
from services.price import PriceService
from services.settings import SettingsService
from services.steam_auth import SteamAuthService
from steam.client import SteamClient
from steam.exceptions import (
    ApiException,
    ConfirmationExpected,
    InvalidCredentials,
    OrderRefused,
    ProxyConnectionError,
    TooManyRequests,
)
from steam.limiter import RateLimiter

LOOP_PAUSE = 5 * 60
# Достаточно подождать. ValidationError — Steam ответил не так, как мы ждём
PASSING_ERRORS = (RequestException, ApiException, TooManyRequests, ConfirmationExpected, OrderRefused, ValidationError)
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
    # Между кругами продажи работают помощники. Курьеры заняты редко и недолго, поэтому они вне очереди, остальные чередуются
    couriers = [CourierBot(steam, prices, MarketItemService(), CourierService(), settings.parser)] if settings.parser.couriers else []
    # Выключенной закупке тоже есть дело: снять заявки, которые она поставила
    buyer = BuyerBot(steam, prices, MarketItemService(), OrderService(account.id), SettingsService())
    helpers: list[BaseBot] = [buyer]
    if settings.parser.is_on:
        helpers.append(ParserBot(steam, wallet, prices, MarketItemService(), settings.parser))
    inventories = InventoryService(account.id, steam, stopper, timedelta(minutes=settings.inventory_lifetime))
    bots: list[BaseBot] = [HistoryBot(account.id, steam, DealService(), AccountService(), inventories)]
    if settings.seller.is_on:
        orders = OrderService(account.id)
        bots.append(SellerBot(account.id, steam, wallet, inventories, prices, IgnoredItemService(), LotService(), orders, settings.seller))
    else:
        log.warning('Продажа выключена, включить её можно на странице «Торговля»')

    if settings.cancel_all_on_start and not is_resumed:
        CancelerBot(steam, OrderService(account.id)).process()

    next_round = 0.0
    while True:
        if time.monotonic() >= next_round:
            for bot in bots:
                is_finished = run(bot, steam)
            # Прерванную продажу повторяем скоро. Сбой в истории сделок не в счёт: она в списке раньше продавца
            next_round = time.monotonic() + (settings.sell_every * 60 if is_finished else LOOP_PAUSE)
        # Запросы к Steam у всех общие, поэтому между кругами продажи всё время достаётся помощникам
        helper = next((bot for bot in (*couriers, *helpers) if bot.has_work()), None)
        if helper in helpers and not (helper is buyer and buyer.is_stopping):  # пока закупка снимает заявки, она первая
            helpers.append(helpers.pop(helpers.index(helper)))  # в следующий раз первым пойдёт другой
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
