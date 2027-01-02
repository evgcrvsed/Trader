import hashlib
import os
import time
from typing import Any

from core.crypto import check_password, decrypt, encrypt, hash_password
from core.language import Language, TranslatedError, set_language
from db.session import get_db
from repositories.setting import SettingRepository
from schemas.bargain import SaleState
from schemas.settings import TradeSettings
from schemas.telegram import TelegramSettings


MIN_PASSWORD_LENGTH = 10


class WeakPassword(TranslatedError):
    pass


class SettingsService:
    def get_trade(self) -> TradeSettings:
        return TradeSettings.model_validate(self._get('trade') or {})

    def save_trade(self, settings: TradeSettings) -> None:
        self._save('trade', settings.model_dump())

    def get_sale(self) -> SaleState:
        return SaleState.model_validate(self._get('sale') or {})

    def save_sale(self, state: SaleState) -> None:
        self._save('sale', state.model_dump(mode='json'))

    def get_telegram(self) -> TelegramSettings | None:
        saved = self._get('telegram')
        return TelegramSettings.model_validate(saved | {'token': decrypt(saved['token'])}) if saved else None

    def save_telegram(self, settings: TelegramSettings | None) -> None:
        self._save('telegram', settings.model_dump() | {'token': encrypt(settings.token)} if settings else None)

    def has_password(self) -> bool:
        return self._get('cabinet_password') is not None

    def set_password(self, password: str) -> None:
        if len(password) < MIN_PASSWORD_LENGTH:
            raise WeakPassword('Пароль должен быть не короче %d символов', MIN_PASSWORD_LENGTH)
        self._save('cabinet_password', hash_password(password))

    def get_password_key(self) -> str:
        """Отпечаток пароля: вход, сделанный с прежним паролем, его не знает."""
        return hashlib.sha256((self._get('cabinet_password') or '').encode()).hexdigest()[:16]

    def check_password(self, password: str) -> bool:
        return check_password(password, self._get('cabinet_password'))

    def set_language(self, language: Language) -> None:
        self._save('language', language)
        set_language(language)

    def apply_language(self) -> None:
        set_language(Language(self._get('language') or Language.RU))

    def set_timezone(self, timezone: str) -> None:
        self._save('timezone', timezone)
        self.apply_timezone()

    def apply_timezone(self) -> None:
        """Время в логах показываем по часам пользователя, а не контейнера."""
        if (timezone := self._get('timezone')) and hasattr(time, 'tzset'):
            os.environ['TZ'] = timezone
            time.tzset()

    @staticmethod
    def _get(name: str) -> Any:
        with get_db() as session:
            setting = SettingRepository(session).get_by_id(name)
            return setting.value if setting else None

    @staticmethod
    def _save(name: str, value: Any) -> None:
        with get_db() as session:
            SettingRepository(session).save(name, value)
