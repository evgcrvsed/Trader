"""Единственная точка входа в проект.

python main.py                  открыть кабинет на http://localhost:8321
python main.py import-old data  перенести .env и старые файлы из папки data в PostgreSQL
python main.py set-password     задать пароль кабинета, сам пароль читается с ввода
"""

import argparse
import logging
import sys
from pathlib import Path

import uvicorn
from sqlalchemy.exc import OperationalError

from api.app import create_app
from core.config import CabinetSettings, DatabaseSettings
from core.language import tr
from core.logger import set_telegram, set_verbose, setup_logging
from db.session import init_db
from services.farming import CardManager
from services.proxy import ProxyWatch
from services.legacy_import import import_old_storage
from services.settings import SettingsService, WeakPassword
from services.trading import TradingManager

log = logging.getLogger('Бот')


def open_cabinet() -> None:
    settings = CabinetSettings()
    trading = TradingManager()
    trading.resume()
    cards = CardManager()
    cards.start()
    proxies = ProxyWatch()
    proxies.start()
    log.info('Кабинет открыт: %s', settings.address or f'http://localhost:{settings.port}')
    uvicorn.run(
        create_app(trading, cards, proxies, settings), host=settings.host, port=settings.port, log_config=None, access_log=False,
        forwarded_allow_ips='*' if settings.is_public else None,  # адрес посетителя сообщает Caddy, напрямую сюда не попасть
    )


def set_password() -> None:
    try:
        SettingsService().set_password(sys.stdin.readline().rstrip('\r\n'))
    except WeakPassword as error:
        sys.exit(str(error))
    print(tr('Пароль сохранён'))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Бот для торговли на маркете Steam. Без команды открывает кабинет.')
    commands = parser.add_subparsers(dest='command', metavar='команда')
    commands.add_parser('import-old', help='перенести .env и старые файлы в PostgreSQL').add_argument('folder', type=Path)
    commands.add_parser('set-password', help='задать пароль кабинета')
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
    settings.apply_language()
    set_verbose(settings.get_trade().verbose_logs)
    set_telegram(settings.get_telegram())

    if args.command == 'import-old':
        import_old_storage(args.folder.resolve())
    elif args.command == 'set-password':
        set_password()
    else:
        open_cabinet()


if __name__ == '__main__':
    main()
