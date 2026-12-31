"""Разовый перенос старого хранилища (.env и data/*.json) в PostgreSQL. Старый игнор не переносим: цены пора проверить заново."""

import json
import logging
from pathlib import Path

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from core.config import APP_DIR
from schemas.account import AccountCreate
from schemas.sniper_item import SniperItemCreate
from domain.links import get_item_name
from services.account import AccountService, LoginTaken
from services.market_item import MarketItemService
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
    _import_sniper(folder / 'sniper.json')
    _import_sniper(folder / 'sniper_trash.json')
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


def _import_sniper(path: Path) -> None:
    if not path.exists():
        log.info('%s: файла нет, пропускаю', path.name)
        return
    items = [_convert_item(old) for old in _read_json(path).values()]
    added = SniperItemService().add(items)
    log.info('%s: предметов %d, новых %d', path.name, len(items), added)


def _convert_item(old: dict) -> SniperItemCreate:
    fields = {OLD_NAMES.get(name, name): value for name, value in old.items()}
    fields['item_nameid'] = fields.get('item_nameid') or None
    if fields.get('status') == 'AFK':
        fields['status'] = 'IDLE'
    defaults = SniperItemCreate.from_url(old['url']).model_dump()
    return SniperItemCreate.model_validate({**defaults, **fields})


def _import_game(path: Path) -> None:
    names = [get_item_name(url) for url in _read_json(path)]
    MarketItemService().add(path.stem, names)
    log.info('%s: предметов %d', path.name, len(names))


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8'))
