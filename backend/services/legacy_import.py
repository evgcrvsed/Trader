"""Разовый перенос старого хранилища (.env и data/*.json) в PostgreSQL. Старый игнор не переносим: цены пора проверить заново."""

import json
import logging
from pathlib import Path

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from core.config import APP_DIR
from schemas.account import AccountCreate
from domain.links import get_item_name
from services.account import AccountService, LoginTaken
from services.market_item import MarketItemService

log = logging.getLogger('Импорт')


class OldAccount(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix='STEAM_', env_file=APP_DIR.parent / '.env', extra='ignore', hide_input_in_errors=True,
    )

    login: str
    password: str
    shared_secret: str
    identity_secret: str
    steam_id: str


def import_old_storage(folder: Path) -> None:
    """Старые файлы не меняет. Повторный запуск ничего не задвоит."""
    _import_account()
    for path in sorted(folder.glob('[0-9]*.json')):
        _import_game(path)


def _import_account() -> None:
    try:
        AccountService().create(AccountCreate(**OldAccount().model_dump()))
    except ValidationError:
        log.info('.env: данных аккаунта нет, пропускаю')
    except LoginTaken:
        log.info('.env: такой аккаунт уже есть')
    else:
        log.info('.env: аккаунт перенесён')


def _import_game(path: Path) -> None:
    names = [get_item_name(url) for url in _read_json(path)]
    MarketItemService().add(path.stem, names)
    log.info('%s: предметов %d', path.name, len(names))


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8'))
