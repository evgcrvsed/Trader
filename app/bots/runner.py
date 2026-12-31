import logging
import time

from requests.exceptions import ConnectionError, Timeout

from bots.canceler import CancelerBot
from bots.parser import ParserBot
from bots.seller import SellerBot
from bots.sniper import SniperBot
from domain.pricing import format_rub
from schemas.account import AccountRead
from schemas.settings import TradeSettings
from services.ignored_item import IgnoredItemService
from services.parsed_game import ParsedGameService
from services.sniper_item import SniperItemService
from services.steam_auth import SteamAuthService

LOOP_PAUSE = 30

log = logging.getLogger('Бот')


def trade(account: AccountRead, settings: TradeSettings) -> None:
    """Входит в Steam и по кругу запускает продавца, снайпера и сборщика."""
    steam, wallet = SteamAuthService().connect(account)
    log.info('Вошёл в Steam, баланс %s', format_rub(wallet.balance))

    bots = [
        SellerBot(steam, wallet, IgnoredItemService(), settings.seller),
        SniperBot(steam, SniperItemService(), settings.sniper),
        ParserBot(steam, ParsedGameService(), settings.parser),
    ]

    if settings.cancel_all_on_start:
        CancelerBot(steam).process()

    while True:
        try:
            for bot in bots:
                bot.process()
        except (ConnectionError, Timeout) as error:
            log.warning('Пропала связь со Steam (%s), повторю через %d с', type(error).__name__, LOOP_PAUSE)
        time.sleep(LOOP_PAUSE)
