"""Разовый перенос старого хранилища (.env, data/*.json и database.db) в PostgreSQL."""

import json
import logging
import sqlite3
from pathlib import Path

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from core.config import APP_DIR
from schemas.account import AccountCreate
from schemas.ignored_item import IgnoredItemCreate
from schemas.sniper_item import SniperItemCreate
from services.account import AccountService, LoginTaken
from services.ignored_item import IgnoredItemService
from services.parsed_game import ParsedGameService
from services.sniper_item import SniperItemService

log = logging.getLogger('Импорт')

OLD_NAMES = {'id': 'item_nameid', 'sell_order': 'market_sell'}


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
    _import_sniper(folder / 'sniper.json', in_trash=False)
    _import_sniper(folder / 'sniper_trash.json', in_trash=True)
    for path in sorted(folder.glob('[0-9]*.json')):
        _import_game(path)
    _import_ignored(folder / 'database.db')


def _import_account() -> None:
    try:
        AccountService().create(AccountCreate(**OldAccount().model_dump()))
    except ValidationError:
        log.info('.env: данных аккаунта нет, пропускаю')
    except LoginTaken:
        log.info('.env: такой аккаунт уже есть')
    else:
        log.info('.env: аккаунт перенесён')


def _import_sniper(path: Path, in_trash: bool) -> None:
    if not path.exists():
        log.info('%s: файла нет, пропускаю', path.name)
        return
    items = [_convert_item(old, in_trash) for old in _read_json(path).values()]
    added = SniperItemService().add(items)
    log.info('%s: предметов %d, новых %d', path.name, len(items), added)


def _convert_item(old: dict, in_trash: bool) -> SniperItemCreate:
    fields = {OLD_NAMES.get(name, name): value for name, value in old.items()}
    fields['item_nameid'] = fields.get('item_nameid') or None
    defaults = SniperItemCreate.from_url(old['url']).model_dump()
    return SniperItemCreate.model_validate({**defaults, **fields, 'in_trash': in_trash})


def _import_game(path: Path) -> None:
    urls = list(_read_json(path))
    ParsedGameService().save(path.stem, urls)
    log.info('%s: ссылок %d', path.name, len(urls))


def _import_ignored(path: Path) -> None:
    if not path.exists():
        log.info('%s: файла нет, пропускаю', path.name)
        return
    connection = sqlite3.connect(f'{path.as_uri()}?mode=ro', uri=True)
    try:
        names = [name for (name,) in connection.execute('SELECT market_hash_name FROM ignored_items ORDER BY id')]
    finally:
        connection.close()
    for name in names:
        IgnoredItemService().create(IgnoredItemCreate(market_hash_name=name))
    log.info('%s: предметов в игноре %d', path.name, len(names))


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8'))
