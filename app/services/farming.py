import logging
import threading
from datetime import datetime, timedelta

from bots.cards import CardFarmer
from bots.runner import EXPECTED_ERRORS, explain
from schemas.account import AccountRead
from schemas.settings import CardSettings
from services.account import AccountService
from services.card import CardService
from services.settings import SettingsService
from services.steam_auth import SteamAuthService
from steam.exceptions import PlayingElsewhere, TooManyRequests
from steam.limiter import RateLimiter

LOOK_EVERY = 8 * 60 * 60  # новые игры покупают нечасто
RETRY_PAUSE = 15 * 60

log = logging.getLogger(CardFarmer.name)


class CardManager:
    """Поток, который выбивает карточки. С торговлей он не связан: карточки падают и тогда, когда она стоит."""

    def __init__(self) -> None:
        self._changed = threading.Event()
        self._farmer: CardFarmer | None = None
        self._note = ''

    @property
    def activity(self) -> str:
        """Чем занят поток, для кабинета."""
        return self._farmer.activity if self._farmer else self._note

    @property
    def playing(self) -> set[str]:
        return {game.app_id for game in self._farmer.playing} if self._farmer else set()

    def start(self) -> None:
        threading.Thread(target=self._work, name='cards', daemon=True).start()

    def wake(self) -> None:
        """Владелец что-то поменял в кабинете: не ждать до следующей проверки."""
        self._changed.set()

    @staticmethod
    def pick_account() -> AccountRead | None:
        """Карточки выбиваем на том аккаунте, который торгует: там их и продадут."""
        return min(AccountService().get_all(), key=lambda account: (not account.is_trading, account.id), default=None)

    def _work(self) -> None:
        while True:
            self._changed.clear()
            pause, self._note = LOOK_EVERY, ''
            account = self.pick_account()
            if account:
                try:
                    self._farm(account)
                    if self._get_settings().is_on:
                        self._note = f'Новые игры проверю в {format_later(pause)}'
                except PlayingElsewhere:
                    pause = RETRY_PAUSE
                    self._note = f'Ты сейчас играешь сам. Вернусь к карточкам в {format_later(pause)}'
                    log.info('Владелец играет сам, вернусь через %d мин', pause // 60)
                except EXPECTED_ERRORS as error:
                    pause = RateLimiter.PENALTY if isinstance(error, TooManyRequests) else RETRY_PAUSE
                    self._note = f'{explain(error)}. Попробую снова в {format_later(pause)}'
                    log.warning('%s. Попробую снова через %d мин', explain(error), pause // 60)
                except Exception:
                    pause = RETRY_PAUSE
                    self._note = f'Сбой, подробности в логах. Попробую снова в {format_later(pause)}'
                    log.exception('Сбой, попробую через %d мин', pause // 60)
            self._changed.wait(pause)

    def _farm(self, account: AccountRead) -> None:
        client, _ = SteamAuthService().connect(account)
        connection = SteamAuthService().get_connection(account)
        self._farmer = CardFarmer(client, connection, CardService(account.id), self._get_settings, self._changed)
        try:
            self._farmer.process()
        finally:
            self._farmer = None

    @staticmethod
    def _get_settings() -> CardSettings:
        """Читаем каждый раз заново, чтобы выключатель в кабинете действовал сразу."""
        return SettingsService().get_trade().cards


def format_later(seconds: int) -> str:
    return (datetime.now() + timedelta(seconds=seconds)).strftime('%H:%M')
