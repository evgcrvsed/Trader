import os
import time
from typing import Any

from core.crypto import check_password, hash_password
from db.session import get_db
from repositories.setting import SettingRepository
from schemas.settings import TradeSettings


MIN_PASSWORD_LENGTH = 10


class WeakPassword(Exception):
    pass


class SettingsService:
    def get_trade(self) -> TradeSettings:
        return TradeSettings.model_validate(self._get('trade') or {})

    def save_trade(self, settings: TradeSettings) -> None:
        self._save('trade', settings.model_dump())

    def has_password(self) -> bool:
        return self._get('cabinet_password') is not None

    def set_password(self, password: str) -> None:
        if len(password) < MIN_PASSWORD_LENGTH:
            raise WeakPassword(f'Пароль должен быть не короче {MIN_PASSWORD_LENGTH} символов')
        self._save('cabinet_password', hash_password(password))

    def check_password(self, password: str) -> bool:
        return check_password(password, self._get('cabinet_password'))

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
