import logging
import threading
import time
from collections.abc import Callable
from contextlib import suppress

from bots.runner import EXPECTED_ERRORS, NAME, NewSettings, explain, get_cause, trade
from bots.seller import SellerBot
from core.control import Stopper, StopRequested
from core.live import live
from core.telegram import IMPORTANT
from schemas.account import AccountRead
from services.account import AccountService
from services.settings import SettingsService
from steam.exceptions import InvalidCredentials, TooManyRequests
from steam.limiter import RateLimiter

RETRY_PAUSE = 15 * 60
CRASH_PAUSE = 30 * 60
STOP_TIMEOUT = 40

log = logging.getLogger(NAME)


class AlreadyTrading(Exception):
    pass


class TradingManager:
    """Запускает и останавливает торговлю. Аккаунт один за раз: лимит запросов к Steam у них был бы общий."""

    def __init__(self, run: Callable[[AccountRead, Stopper, bool], None] | None = None) -> None:
        self.accounts = AccountService()
        self._run = run or self._trade
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stopper = Stopper()
        self.account_id: int | None = None
        self._is_restarting = False  # меняем настройки: для владельца бот всё это время работает
        self._changed: set[str] = set()  # боты, чьи настройки поменяли
        self._change: NewSettings | None = None  # с чего начать, если запускаемся из-за настроек
        self._settings_changed = threading.Event()
        threading.Thread(target=self._watch_settings, name='settings', daemon=True).start()

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def is_on(self) -> bool:
        """Для владельца бот работает и в те секунды, пока перезапускается с новыми настройками."""
        return self.is_running or self._is_restarting

    def start(self, account_id: int, is_resumed: bool = False, change: NewSettings | None = None) -> None:
        with self._lock:
            if self.is_running:
                raise AlreadyTrading
            self.accounts.set_trading(account_id, True)
            self.account_id, self._change = account_id, change
            self._stopper = Stopper()
            self._thread = threading.Thread(
                target=self._work, args=(account_id, self._stopper, is_resumed), name='trading', daemon=True,
            )
            self._thread.start()

    def stop(self) -> None:
        if self.account_id is not None:
            self.accounts.set_trading(self.account_id, False)
        self._halt()

    def _halt(self) -> None:
        with self._lock:
            self._stopper.stop()
            if self._thread:
                self._thread.join(STOP_TIMEOUT)

    def apply_settings(self, bot: str) -> None:
        """Настройки этого бота изменились. Торговля читает их при запуске, поэтому перезапускаем её, если она идёт."""
        self._changed.add(bot)
        self._settings_changed.set()

    def _watch_settings(self) -> None:
        while self._settings_changed.wait():
            self._settings_changed.clear()
            changed, self._changed = self._changed, set()
            account_id = self.account_id
            if not changed or not self.is_running or account_id is None:
                continue
            log.info('Настройки изменились, перезапускаю торговлю с новыми')
            self._is_restarting = True
            # Круг продажи остаётся по расписанию, если его самого настройки не касаются
            change = NewSettings(changed, None if SellerBot.name in changed else live.next_round)
            try:
                self._halt()
                self._thread.join()  # запрос к Steam может тянуться и дольше обычного ожидания
                account = self.accounts.get(account_id)
                if account and account.is_trading:
                    with suppress(AlreadyTrading):
                        self.start(account_id, is_resumed=True, change=change)
                else:  # за это время нажали «Остановить»
                    log.info('Торговля остановлена', extra=IMPORTANT)
            finally:
                self._is_restarting = False

    def resume(self) -> None:
        """После перезапуска контейнера продолжает то, что не останавливали кнопкой."""
        for account in self.accounts.get_all():
            if account.is_trading:
                log.info('Продолжаю торговлю после перезапуска')
                self.start(account.id, is_resumed=True)
                return

    def _work(self, account_id: int, stopper: Stopper, is_resumed: bool) -> None:
        try:
            while True:
                started_at = time.monotonic()
                try:
                    self._run(self.accounts.get(account_id), stopper, is_resumed)
                except EXPECTED_ERRORS as error:
                    if isinstance(error, InvalidCredentials) and time.monotonic() - started_at > RETRY_PAUSE:
                        log.info('Вход в Steam закончился, он живёт сутки. Вхожу заново')
                    else:
                        pause = RateLimiter.PENALTY if isinstance(error, TooManyRequests) else RETRY_PAUSE
                        log.warning('%s. Попробую снова через %d мин', explain(error), pause // 60)
                        with live.rest(explain(error), pause, get_cause(error)):
                            stopper.pause(pause)
                except Exception:
                    log.exception('Торговля прервалась, продолжу через %d мин', CRASH_PAUSE // 60)
                    with live.rest('Отдыхаю после сбоя, подробности в журнале', CRASH_PAUSE, 'crash'):
                        stopper.pause(CRASH_PAUSE)
                is_resumed = True
        except StopRequested:
            if not self._is_restarting:
                log.info('Торговля остановлена', extra=IMPORTANT)
        finally:
            live.stop()

    def _trade(self, account: AccountRead, stopper: Stopper, is_resumed: bool) -> None:
        change, self._change = self._change, None
        trade(account, SettingsService().get_trade(), stopper, is_resumed, change)
