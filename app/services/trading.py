import logging
import threading
import time
from collections.abc import Callable

from bots.runner import EXPECTED_ERRORS, explain, trade
from core.control import Stopper, StopRequested
from core.telegram import IMPORTANT
from schemas.account import AccountRead
from services.account import AccountService
from services.settings import SettingsService
from steam.exceptions import InvalidCredentials, TooManyRequests
from steam.limiter import RateLimiter

RETRY_PAUSE = 15 * 60
CRASH_PAUSE = 30 * 60
STOP_TIMEOUT = 40

log = logging.getLogger('Бот')


class AlreadyTrading(Exception):
    pass


class LastMessage(logging.Handler):
    """Помнит последнюю строку лога, чтобы кабинет показывал, чем бот занят."""

    def __init__(self) -> None:
        super().__init__(logging.INFO)
        self.text = ''

    def emit(self, record: logging.LogRecord) -> None:
        self.text = f'{record.name}: {record.getMessage()}'


class TradingManager:
    """Запускает и останавливает торговлю. Аккаунт один за раз: лимит запросов к Steam у них был бы общий."""

    def __init__(self, run: Callable[[AccountRead, Stopper, bool], None] | None = None) -> None:
        self.accounts = AccountService()
        self._run = run or self._trade
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stopper = Stopper()
        self._last_message = LastMessage()
        self.account_id: int | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def activity(self) -> str:
        return self._last_message.text if self.is_running else ''

    def start(self, account_id: int, is_resumed: bool = False) -> None:
        with self._lock:
            if self.is_running:
                raise AlreadyTrading
            self.accounts.set_trading(account_id, True)
            self.account_id = account_id
            self._stopper = Stopper()
            self._last_message.text = ''
            self._thread = threading.Thread(
                target=self._work, args=(account_id, self._stopper, is_resumed), name='trading', daemon=True,
            )
            self._thread.start()

    def stop(self) -> None:
        with self._lock:
            if self.account_id is not None:
                self.accounts.set_trading(self.account_id, False)
            self._stopper.stop()
            if self._thread:
                self._thread.join(STOP_TIMEOUT)

    def resume(self) -> None:
        """После перезапуска контейнера продолжает то, что не останавливали кнопкой."""
        for account in self.accounts.get_all():
            if account.is_trading:
                log.info('Продолжаю торговлю после перезапуска')
                self.start(account.id, is_resumed=True)
                return

    def _work(self, account_id: int, stopper: Stopper, is_resumed: bool) -> None:
        logging.getLogger().addHandler(self._last_message)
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
                        stopper.pause(pause)
                except Exception:
                    log.exception('Торговля прервалась, продолжу через %d мин', CRASH_PAUSE // 60)
                    stopper.pause(CRASH_PAUSE)
                is_resumed = True
        except StopRequested:
            log.info('Торговля остановлена', extra=IMPORTANT)
        finally:
            logging.getLogger().removeHandler(self._last_message)

    @staticmethod
    def _trade(account: AccountRead, stopper: Stopper, is_resumed: bool) -> None:
        trade(account, SettingsService().get_trade(), stopper, is_resumed)
