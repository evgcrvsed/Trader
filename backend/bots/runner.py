import logging
import threading
from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial

from pydantic import ValidationError
from requests import Response
from requests.exceptions import RequestException

from bots.bargains import BargainBot
from bots.base import BaseBot
from bots.buyer import BuyerBot
from bots.canceler import CancelerBot
from bots.couriers import CourierBot
from bots.history import HistoryBot
from bots.parser import ParserBot
from bots.seller import SellerBot
from bots.watcher import WatcherBot
from core.control import Stopper, StopRequested
from core.language import tr
from core.live import Step, live
from core.telegram import IMPORTANT
from domain.pricing import format_rub
from schemas.account import AccountRead
from schemas.settings import TradeSettings
from services.account import AccountService
from services.bargain import BargainService
from services.courier import CourierService
from services.deal import DealService
from services.ignored_item import IgnoredItemService
from services.inventory import InventoryService
from services.lot import LotService
from services.market_item import MarketItemService
from services.order import OrderService
from services.price import PriceService
from services.proxy import ProxyService
from services.purchase import PurchaseService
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
from steam.readers import AccountReader, GuestPool, Reader

LOOP_PAUSE = 5 * 60
RETRY_PAUSE = 15 * 60
LONGEST_PAUSE = 4 * 60 * 60
RESEARCH_PAUSE = 20
LONG_WAIT = 60  # обычная пауза между запросами — секунды
# Достаточно подождать. ValidationError — Steam ответил не так, как мы ждём
PASSING_ERRORS = (RequestException, ApiException, TooManyRequests, ConfirmationExpected, OrderRefused, ValidationError)
EXPECTED_ERRORS = (*PASSING_ERRORS, InvalidCredentials, ProxyConnectionError)  # нужно входить заново

NAME = 'Бот'

log = logging.getLogger(NAME)


@dataclass
class NewSettings:
    """Торговля началась заново, потому что владелец поменял настройки."""

    changed: Collection[str]  # имена ботов, которых это касается: они работают первыми, чтобы перемену было видно сразу
    next_round: datetime | None  # когда по расписанию следующий круг продажи. None — прямо сейчас


def trade(
    account: AccountRead, settings: TradeSettings, stopper: Stopper, is_resumed: bool = False, change: NewSettings | None = None,
) -> None:
    """Входит в Steam и по кругу запускает включённых ботов, пока не остановят."""
    live.show(Step(NAME, 'Вхожу в Steam'))
    limiter = RateLimiter(settings.requests_per_minute, partial(wait_turn, stopper))
    limiter.sit_out()
    steam, wallet = SteamAuthService().connect(account, limiter)
    log.info(
        'Всё запущено: вошёл в Steam, баланс %s, дешевле %s маркет не продаёт',
        format_rub(wallet.balance), format_rub(wallet.lowest_price), extra=None if change else IMPORTANT,
    )

    prices = PriceService(steam, timedelta(minutes=settings.price_lifetime))
    guests_stopper = Stopper()
    proxies = ProxyService()
    guests = GuestPool(
        proxies.get_working, proxies.save_refusal, wallet.currency, guests_stopper, note_guest, settings.proxy_requests_per_minute,
    )

    def make_researchers(reader: Reader) -> list[BaseBot]:
        """Те, кто только читает маркет: им всё равно, кто это делает, аккаунт или гости через прокси. Сначала самые важные."""
        researchers: list[BaseBot] = []
        if settings.bargains.is_on:
            bargains, purchases = BargainService(account.id), PurchaseService(account.id)
            researchers.append(BargainBot(steam, reader, MarketItemService(), bargains, purchases, settings.bargains, stopper.pause))
        if isinstance(reader, GuestPool):  # аккаунт и так смотрит на свои заявки, когда узнаёт для закупки точные цены
            researchers.append(WatcherBot(steam, reader, MarketItemService(), OrderService(account.id), SettingsService()))
        if settings.parser.is_on:
            researchers.append(ParserBot(steam, reader, MarketItemService(), settings.parser))
        return researchers

    # Между кругами продажи работают помощники. Курьеры заняты редко и недолго, поэтому они вне очереди, остальные чередуются
    couriers = [CourierBot(steam, prices, MarketItemService(), CourierService(), settings.parser)] if settings.parser.couriers else []
    if not change:
        BuyerBot.forget(account.id)
    # Выключенной закупке тоже есть дело: снять заявки, которые она поставила
    buyer = BuyerBot(steam, prices, MarketItemService(), OrderService(account.id), SettingsService())
    researchers = make_researchers(AccountReader(steam))
    helpers: list[BaseBot] = sorted([buyer, *researchers], key=lambda bot: bot.name != BargainBot.name)  # распродажа не ждёт
    if change:
        helpers.sort(key=lambda bot: bot.name not in change.changed)
    inventories = InventoryService(account.id, steam, stopper, timedelta(minutes=settings.inventory_lifetime))
    history = HistoryBot(account.id, steam, DealService(), AccountService(), inventories)
    bots: list[BaseBot] = [history]
    if settings.seller.is_on:
        orders = OrderService(account.id)
        bots.append(SellerBot(account.id, steam, wallet, inventories, prices, IgnoredItemService(), LotService(), orders, settings.seller))
    else:
        log.warning('Продажа выключена, включить её можно в настройках продажи')

    if settings.cancel_all_on_start and (not change or CancelerBot.is_interrupted):
        CancelerBot(steam, OrderService(account.id)).process()
        saved = SettingsService().get_trade()  # пока снимали, владелец мог что-то поменять
        saved.cancel_all_on_start = False  # это просьба на один раз
        SettingsService().save_trade(saved)

    def get_busy() -> list[BaseBot]:
        """У кого есть дело. Читать маркет, пока есть прокси, аккаунту незачем, даже если они сейчас отдыхают."""
        return [bot for bot in (*couriers, *helpers) if not (bot in researchers and guests.has_proxies) and bot.has_work()]

    guests.refresh()
    threading.Thread(target=research, args=(make_researchers(guests), guests, guests_stopper), name='guests', daemon=True).start()
    live.next_round = change.next_round if change else None
    try:
        if live.next_round and live.next_round > datetime.now(UTC):  # что успели купить до смены настроек, закупка узнаёт из сделок: иначе закажет второй раз
            history.is_brief = True
            run(history, steam)
            history.is_brief = False
        while True:
            if live.next_round is None or live.next_round <= datetime.now(UTC):
                live.queue = [bot.name for bot in get_busy()]
                for bot in bots:
                    is_finished = run(bot, steam)
                # Прерванную продажу повторяем скоро. Сбой в истории сделок не в счёт: она в списке раньше продавца
                pause = settings.sell_every * 60 if is_finished else LOOP_PAUSE
                live.next_round = datetime.now(UTC) + timedelta(seconds=pause)
            # Запросы к Steam у всех общие, поэтому между кругами продажи всё время достаётся помощникам
            helper, *others = get_busy() or [None]
            if helper in helpers and not (helper is buyer and buyer.is_stopping):  # пока закупка снимает заявки, она первая
                helpers.append(helpers.pop(helpers.index(helper)))  # в следующий раз первым пойдёт другой
            live.queue = [bot.name for bot in others]
            if not (helper and run(helper, steam)):
                reason, cause = ('Отдыхаю после сбоя', 'crash') if helper else ('Всё сделано, отдыхаю', 'done')
                live.next_round = datetime.now(UTC) + timedelta(seconds=LOOP_PAUSE)
                live.show_rest(reason, LOOP_PAUSE, cause)
                stopper.pause(LOOP_PAUSE)
                live.next_round = None  # и после сбоя первым идёт продавец
    finally:
        guests_stopper.stop()


def research(bots: list[BaseBot], guests: GuestPool, stopper: Stopper) -> None:
    """Пока аккаунт торгует, маркет читают гости через прокси: это идёт отдельно и никому не мешает.

    bots — по важности: распродажу смотрят раз в несколько дней и недолго, а парсер работает всё остальное время.
    """
    for bot in bots:
        bot.board = live.aside
    while not stopper.is_stopped:
        try:
            guests.refresh()
            busy = [bot for bot in bots if guests.is_ready(bot.desk) and bot.has_work()]
            live.aside.queue = [bot.name for bot in busy[1:]]
            if not (busy and run(busy[0])):
                live.aside.stop()
                stopper.pause(RESEARCH_PAUSE)
        except StopRequested:
            break
        except Exception:  # например, база на секунду пропала
            log.exception('Сбой при чтении через прокси, попробую ещё раз')
            stopper.wait(RESEARCH_PAUSE)
    live.aside.stop()


def note_guest(response: Response, **_) -> None:
    live.note_request('proxies', response.ok, response.elapsed.total_seconds())


def wait_turn(stopper: Stopper, seconds: float) -> None:
    """Пауза перед каждым запросом к маркету. Длинной она бывает, только когда Steam попросил не частить."""
    if seconds > LONG_WAIT:
        with live.rest('Steam просит не частить, молчу', seconds, 'steam'):
            stopper.pause(seconds)
    else:
        stopper.pause(seconds)


def run(bot: BaseBot, steam: SteamClient | None = None) -> bool:
    """Один проход бота. False — прервался из-за сбоя, продолжит в следующий раз. Без steam — бот работает без входа."""
    try:
        bot.process()
    except PASSING_ERRORS as error:
        bot.log.warning('Прервался, продолжу позже: %s', explain(error))
        # После 429 молчим. Если умер и вход, это покажет первый же запрос после паузы
        if steam and not isinstance(error, TooManyRequests) and not steam.is_session_alive():
            raise InvalidCredentials('Вход больше не действует') from None
        return False
    except (InvalidCredentials, ProxyConnectionError):
        raise
    except Exception:  # сломался один бот, остальные ни при чём
        bot.log.exception('Сбой, попробую в следующий раз')
        return False
    return True


def get_pause(error: Exception, refusals: int) -> int:
    """Через сколько секунд пробовать снова. Один и тот же неверный пароль Steam может принять за подбор, поэтому пробуем всё реже."""
    if isinstance(error, TooManyRequests):
        return RateLimiter.PENALTY
    if isinstance(error, InvalidCredentials):
        return min(RETRY_PAUSE * 2 ** refusals, LONGEST_PAUSE)
    return RETRY_PAUSE


def get_cause(error: Exception) -> str:
    """Вид сбоя для кабинета: по нему видно, нужно ли владельцу что-то делать."""
    causes = {InvalidCredentials: 'login', ProxyConnectionError: 'proxy', RequestException: 'network'}
    return next((cause for kind, cause in causes.items() if isinstance(error, kind)), 'steam')


def explain(error: Exception) -> str:
    """Текст ошибок сети содержит адреса с ключами, поэтому называем только вид ошибки."""
    if isinstance(error, RequestException):
        return tr('Нет связи со Steam')
    if isinstance(error, ValidationError):
        fields = ', '.join('.'.join(map(str, item['loc'])) for item in error.errors()[:3])
        return tr('Steam ответил не по форме: %s, %s', error.title, fields)
    text = str(error)
    return text[:1].upper() + text[1:]
