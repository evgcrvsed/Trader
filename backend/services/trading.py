import logging
import threading
import time
from collections.abc import Callable
from contextlib import suppress

from bots.runner import EXPECTED_ERRORS, NAME, RETRY_PAUSE, NewSettings, explain, get_cause, get_pause, trade
from bots.seller import SellerBot
from core.control import Stopper, StopRequested
from core.live import live
from core.telegram import IMPORTANT
from schemas.account import AccountRead
from services.account import AccountService
from services.settings import SettingsService
from steam.exceptions import InvalidCredentials

SETTLE_PAUSE = 1  # несколько настроек подряд — один перезапуск
RESTART_PAUSE = 5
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
        self._rest: tuple[float, str, str] | None = None  # до какого времени отдыхаем после сбоя и почему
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
        """change — перезапускаемся сами ради новых настроек, а не по кнопке."""
        with self._lock:
            if self.is_running:
                raise AlreadyTrading
            if change is None:
                self.accounts.set_trading(account_id, True)
                self._rest = None
            elif not ((account := self.accounts.get(account_id)) and account.is_trading):  # за это время нажали «Остановить»
                log.info('Торговля остановлена', extra=IMPORTANT)
                return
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
            time.sleep(SETTLE_PAUSE)
            changed, self._changed = self._changed, set()
            if not changed or self.account_id is None or not self.is_on:
                continue
            self._is_restarting = True
            try:
                self._restart(changed)
            except Exception:  # например, база на секунду пропала: без второй попытки торговля так бы и стояла
                log.exception('Не вышло перезапустить торговлю, пробую ещё раз')
                time.sleep(RESTART_PAUSE)
                self._changed |= changed
                self._settings_changed.set()
            else:
                self._is_restarting = False

    def _restart(self, changed: set[str]) -> None:
        log.info('Настройки изменились, перезапускаю торговлю с новыми')
        # Круг продажи остаётся по расписанию, если его самого настройки не касаются
        change = NewSettings(changed, None if SellerBot.name in changed else live.next_round)
        self._halt()
        if self._thread:
            self._thread.join()  # запрос к Steam может тянуться и дольше обычного ожидания
        if NAME in changed:  # поменяли сам аккаунт: может, как раз из-за него и отдыхали
            self._rest = None
        with suppress(AlreadyTrading):
            self.start(self.account_id, is_resumed=True, change=change)

    def resume(self) -> None:
        """После перезапуска контейнера продолжает то, что не останавливали кнопкой."""
        for account in self.accounts.get_all():
            if account.is_trading:
                log.info('Продолжаю торговлю после перезапуска')
                self.start(account.id, is_resumed=True)
                return

    def _work(self, account_id: int, stopper: Stopper, is_resumed: bool) -> None:
        try:
            if self._rest and self._rest[0] > time.monotonic():  # новые настройки сбоя не чинят, срок прежний
                until, reason, cause = self._rest
                self._sleep(reason, until - time.monotonic(), cause, stopper)
            refusals = 0  # сколько раз подряд Steam не пустил
            while True:
                started_at = time.monotonic()
                try:
                    self._run(self.accounts.get(account_id), stopper, is_resumed)
                except EXPECTED_ERRORS as error:
                    if isinstance(error, InvalidCredentials) and time.monotonic() - started_at > RETRY_PAUSE:
                        log.info('Вход в Steam закончился, он живёт сутки. Вхожу заново')
                        refusals = 0
                    else:
                        pause = get_pause(error, refusals)
                        refusals = refusals + 1 if isinstance(error, InvalidCredentials) else 0
                        log.warning('%s. Попробую снова через %d мин', explain(error), pause // 60)
                        self._sleep(explain(error), pause, get_cause(error), stopper)
                except Exception:
                    log.exception('Торговля прервалась, продолжу через %d мин', CRASH_PAUSE // 60)
                    self._sleep('Отдыхаю после сбоя, подробности в журнале', CRASH_PAUSE, 'crash', stopper)
                is_resumed = True
        except StopRequested:
            if not self._is_restarting:
                log.info('Торговля остановлена', extra=IMPORTANT)
        finally:
            live.stop()

    def _sleep(self, reason: str, seconds: float, cause: str, stopper: Stopper) -> None:
        self._rest = time.monotonic() + seconds, reason, cause
        with live.rest(reason, seconds, cause):
            stopper.pause(seconds)
        self._rest = None

    def _trade(self, account: AccountRead, stopper: Stopper, is_resumed: bool) -> None:
        change, self._change = self._change, None
        trade(account, SettingsService().get_trade(), stopper, is_resumed, change)
