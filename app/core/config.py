"""Пути и подключение к базе. Всё остальное настраивается в кабинете и хранится в базе."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / 'data'


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='POSTGRES_')

    host: str = 'localhost'
    port: int = 5433
    user: str = 'trader'
    password: str = 'trader'
    db: str = 'trader'

    @property
    def url(self) -> URL:
        return URL.create('postgresql+psycopg', self.user, self.password, self.host, self.port, self.db)


class CabinetSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='CABINET_')

    host: str = '127.0.0.1'
    port: int = 8321
