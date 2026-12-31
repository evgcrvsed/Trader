"""Настройки бота. Берутся из .env в корне проекта, цены везде в копейках."""

from dataclasses import dataclass
from pathlib import Path

from pydantic import Field, NonNegativeFloat, NonNegativeInt, PositiveInt, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / 'data'


class ConfigError(Exception):
    """В .env чего-то не хватает или значение не подходит."""


class EnvSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=APP_DIR.parent / '.env',
        env_file_encoding='utf-8',
        env_ignore_empty=True,
        extra='ignore',
        hide_input_in_errors=True,  # иначе текст ошибки печатает пароли в лог
    )


class AppSettings(EnvSettings):
    log_level: str = 'INFO'
    cancel_all_on_start: bool = True


class SteamSettings(EnvSettings, env_prefix='STEAM_'):
    login: str
    password: str
    shared_secret: str
    identity_secret: str
    steam_id: int


class DatabaseSettings(EnvSettings, env_prefix='POSTGRES_'):
    host: str = 'localhost'
    port: int = 5433
    user: str
    password: str
    db: str

    @property
    def url(self) -> URL:
        return URL.create('postgresql+psycopg', self.user, self.password, self.host, self.port, self.db)


class SellerSettings(EnvSettings, env_prefix='SELLER_'):
    min_price: NonNegativeInt = Field(270, description='предметы не дороже этой цены не продаём')
    max_per_item: PositiveInt = Field(2, description='сколько одинаковых лотов держим на маркете')


class SniperSettings(EnvSettings, env_prefix='SNIPER_'):
    min_spread: NonNegativeFloat = Field(60, description='спред, начиная с которого предмет интересен, %')
    max_buy_price: PositiveInt = Field(50_000, description='дороже не покупаем')
    cheap_price: NonNegativeInt = Field(1_000, description='до этой цены продажи предмет считается дешёвым')
    cheap_min_spread: NonNegativeFloat = Field(100, description='минимальный спред для дешёвых предметов, %')
    max_buy_orders: PositiveInt = Field(850, description='сколько заявок на покупку держим одновременно')


class ParserSettings(EnvSettings, env_prefix='PARSER_'):
    game_id: str = Field('590830', description='какую игру собирает сборщик')
    pages: PositiveInt = Field(11, description='сколько страниц поиска, по 10 предметов')


@dataclass
class Settings:
    app: AppSettings
    steam: SteamSettings
    database: DatabaseSettings
    seller: SellerSettings
    sniper: SniperSettings
    parser: ParserSettings


def load_settings() -> Settings:
    """Читает все настройки сразу и перечисляет ошибки именами переменных из .env."""
    groups, problems = {}, []
    for name, group in Settings.__annotations__.items():
        try:
            groups[name] = group()
        except ValidationError as error:
            prefix = group.model_config.get('env_prefix', '')
            problems += [f'  {prefix}{e["loc"][0]}'.upper() + f': {e["msg"]}' for e in error.errors()]
    if problems:
        raise ConfigError('Проверь файл .env:\n' + '\n'.join(problems))
    return Settings(**groups)
