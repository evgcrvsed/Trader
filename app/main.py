"""Единственная точка входа в проект.

python main.py                  открыть кабинет на http://localhost:8321
python main.py import-old data  перенести .env и старые файлы из папки data в PostgreSQL
python main.py snipe 590830     поставить собранную игру в очередь снайпера
python main.py reparse 590830   собрать игру заново на следующем проходе
"""

import argparse
import logging
import sys
from pathlib import Path

import uvicorn
from sqlalchemy.exc import OperationalError

from core.config import CabinetSettings, DatabaseSettings
from core.logger import set_verbose, setup_logging
from db.session import init_db
from schemas.sniper_item import SniperItemCreate
from services.legacy_import import import_old_storage
from services.parsed_game import ParsedGameService
from services.settings import SettingsService
from services.sniper_item import SniperItemService
from services.trading import TradingManager
from web.app import create_app

log = logging.getLogger('Бот')


def open_cabinet() -> None:
    settings = CabinetSettings()
    trading = TradingManager()
    trading.resume()
    log.info('Кабинет открыт: http://localhost:%d', settings.port)
    uvicorn.run(create_app(trading), host=settings.host, port=settings.port, log_config=None, access_log=False)


def snipe(game_id: str) -> None:
    urls = ParsedGameService().get_urls(game_id)
    if not urls:
        log.error('Игра %s ещё не собрана', game_id)
        return
    try:
        items = [SniperItemCreate.from_url(url) for url in urls]
    except ValueError as error:
        log.error('%s', error)
        return
    added = SniperItemService().add(items)
    log.info('Игра %s: в очередь снайпера добавлено %d, уже были %d', game_id, added, len(urls) - added)


def reparse(game_id: str) -> None:
    if ParsedGameService().forget(game_id):
        log.info('Игра %s: ссылки удалены, сборщик пройдёт её заново', game_id)
    else:
        log.error('Игра %s и так не собрана', game_id)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Бот для торговли на маркете Steam. Без команды открывает кабинет.')
    commands = parser.add_subparsers(dest='command', metavar='команда')
    commands.add_parser('import-old', help='перенести .env и старые файлы в PostgreSQL').add_argument('folder', type=Path)
    commands.add_parser('snipe', help='поставить собранную игру в очередь снайпера').add_argument('game_id')
    commands.add_parser('reparse', help='собрать игру заново на следующем проходе').add_argument('game_id')
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    setup_logging()

    try:
        init_db(DatabaseSettings())
    except OperationalError as error:
        log.error('Нет связи с PostgreSQL: %s', error.orig)
        sys.exit(1)

    settings = SettingsService()
    settings.apply_timezone()
    set_verbose(settings.get_trade().verbose_logs)

    if args.command == 'import-old':
        import_old_storage(args.folder.resolve())
    elif args.command == 'snipe':
        snipe(args.game_id)
    elif args.command == 'reparse':
        reparse(args.game_id)
    else:
        open_cabinet()


if __name__ == '__main__':
    main()
