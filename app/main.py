"""Единственная точка входа в проект.

python main.py                  запустить бота
python main.py import-old       перенести старые data/*.json и database.db в PostgreSQL
python main.py snipe 590830     поставить собранную игру в очередь снайпера
python main.py reparse 590830   собрать игру заново на следующем проходе
"""

import argparse
import logging
import sys
import time

from requests.exceptions import ConnectionError
from sqlalchemy.exc import OperationalError

from bots.canceler import CancelerBot
from bots.parser import ParserBot
from bots.seller import SellerBot
from bots.sniper import SniperBot
from core.config import DATA_DIR, ConfigError, Settings, load_settings
from core.logger import setup_logging
from db.session import init_db
from domain.pricing import format_rub
from schemas.sniper_item import SniperItemCreate
from services.ignored_item import IgnoredItemService
from services.legacy_import import import_old_storage
from services.parsed_game import ParsedGameService
from services.sniper_item import SniperItemService
from services.steam_auth import SteamAuthService
from steam.client import SteamClient

LOOP_PAUSE = 30
CRASH_PAUSE = 30 * 60

log = logging.getLogger('Бот')


def run_bot(settings: Settings) -> None:
    """Входит в Steam и по кругу запускает продавца, снайпера и сборщика."""
    account = settings.steam
    steam = SteamClient(
        username=account.login,
        password=account.password,
        steam_guard={
            'steamid': str(account.steam_id),
            'shared_secret': account.shared_secret,
            'identity_secret': account.identity_secret,
        },
    )
    wallet = SteamAuthService(steam, DATA_DIR / f'session_{account.login}.json').connect()
    log.info('Вошёл в Steam, баланс %s', format_rub(wallet.balance))

    bots = [
        SellerBot(steam, wallet, IgnoredItemService(), settings.seller),
        SniperBot(steam, SniperItemService(), settings.sniper),
        ParserBot(steam, ParsedGameService(), settings.parser),
    ]

    if settings.app.cancel_all_on_start:
        CancelerBot(steam).process()

    while True:
        try:
            for bot in bots:
                bot.process()
        except ConnectionError as error:
            log.warning('Пропала связь со Steam (%s), повторю через %d с', type(error).__name__, LOOP_PAUSE)
        time.sleep(LOOP_PAUSE)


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
    parser = argparse.ArgumentParser(description='Бот для торговли на маркете Steam. Без команды запускает торговлю.')
    commands = parser.add_subparsers(dest='command', metavar='команда')
    commands.add_parser('import-old', help='перенести старые data/*.json и database.db в PostgreSQL')
    commands.add_parser('snipe', help='поставить собранную игру в очередь снайпера').add_argument('game_id')
    commands.add_parser('reparse', help='собрать игру заново на следующем проходе').add_argument('game_id')
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    try:
        settings = load_settings()
    except ConfigError as error:
        print(error, file=sys.stderr)
        return  # код 0: Docker не станет перезапускать, без правки .env это бесполезно

    setup_logging(settings.app.log_level)
    try:
        init_db(settings.database)
    except OperationalError as error:
        log.error('Нет связи с PostgreSQL: %s', error.orig)
        sys.exit(1)

    if args.command == 'import-old':
        import_old_storage(DATA_DIR)
    elif args.command == 'snipe':
        snipe(args.game_id)
    elif args.command == 'reparse':
        reparse(args.game_id)
    else:
        try:
            run_bot(settings)
        except Exception:
            log.exception('Бот упал, пауза 30 минут')
            time.sleep(CRASH_PAUSE)
            sys.exit(1)


if __name__ == '__main__':
    main()
