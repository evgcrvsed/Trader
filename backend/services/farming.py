import logging
import threading
from datetime import datetime, timedelta
from typing import Any

from bots.cards import CardFarmer
from bots.runner import EXPECTED_ERRORS, RETRY_PAUSE, explain, get_pause
from core.language import tr
from schemas.account import AccountRead
from schemas.settings import CardSettings
from services.account import AccountService
from services.card import CardService
from services.settings import SettingsService
from services.steam_auth import SteamAuthService
from steam.exceptions import InvalidCredentials, PlayingElsewhere

LOOK_EVERY = 60 * 60  # вдруг купили новую игру с карточками

log = logging.getLogger(CardFarmer.name)


class CardManager:
    """Поток, который выбивает карточки. Торговле он не мешает, но работает, только пока бот запущен."""

    def __init__(self) -> None:
        self._changed = threading.Event()
        self._farmer: CardFarmer | None = None
        self._note: tuple[Any, ...] = ('',)  # чем занят, когда карточки не выбивает: фраза и значения для неё
        self._cause = ''

    @property
    def activity(self) -> str:
        """Чем занят поток, для кабинета."""
        return self._farmer.activity if self._farmer else tr(*self._note)

    @property
    def cause(self) -> str:
        """Почему пауза: owner — владелец играет, failed — сбой. Пусто — причин для тревоги нет."""
        return 'owner' if self._farmer and self._farmer.connection.is_busy else self._cause

    @property
    def farmer(self) -> CardFarmer | None:
        """Кто сейчас выбивает карточки. None — никто: выключено, выбивать нечего или ждём после сбоя."""
        return self._farmer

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
        refusals = 0  # сколько раз подряд Steam не пустил
        while True:
            self._changed.clear()
            pause, self._note, self._cause = LOOK_EVERY, ('',), ''
            try:
                account = self.pick_account()
                if account and account.is_trading:
                    self._farm(account)
                    refusals = 0
                    if self._get_settings().is_on:
                        self._note = 'Новые игры проверю в %s', format_later(pause)
            except PlayingElsewhere:
                pause = RETRY_PAUSE
                self._note, self._cause = ('Ты сейчас в игре. Вернусь к карточкам в %s', format_later(pause)), 'owner'
                log.info('Владелец играет сам, вернусь через %d мин', pause // 60)
            except EXPECTED_ERRORS as error:
                pause = get_pause(error, refusals)
                refusals = refusals + 1 if isinstance(error, InvalidCredentials) else 0
                self._note, self._cause = ('%s. Попробую снова в %s', explain(error), format_later(pause)), 'failed'
                log.warning('%s. Попробую снова через %d мин', explain(error), pause // 60)
            except Exception:
                pause = RETRY_PAUSE
                self._note, self._cause = ('Сбой, подробности в журнале. Попробую снова в %s', format_later(pause)), 'failed'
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

    def _get_settings(self) -> CardSettings:
        """Читаем каждый раз заново, чтобы и выключатель карточек, и «Остановить» действовали сразу."""
        settings, account = SettingsService().get_trade().cards, self.pick_account()
        settings.is_on = settings.is_on and account is not None and account.is_trading
        return settings


def format_later(seconds: int) -> str:
    return (datetime.now() + timedelta(seconds=seconds)).strftime('%H:%M')
