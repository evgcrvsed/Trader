import random
import time

from bots.base import BaseBot
from schemas.settings import ParserSettings
from services.parsed_game import ParsedGameService
from steam.client import SteamClient
from steam.market import SEARCH_PAGE_SIZE


class ParserBot(BaseBot):
    """Собирает ссылки на предметы игры. Уже собранную игру пропускает."""

    name = 'Сборщик'

    def __init__(self, steam: SteamClient, games: ParsedGameService, settings: ParserSettings) -> None:
        super().__init__(steam)
        self.games = games
        self.settings = settings

    def process(self) -> None:
        game_id, pages = self.settings.game_id, self.settings.pages
        if self.games.is_parsed(game_id):
            self.log.debug('Игра %s уже собрана', game_id)
            return

        urls: dict[str, None] = {}
        for page in range(pages):
            links = self.steam.market.search_links(game_id, start=page * SEARCH_PAGE_SIZE)
            urls.update(dict.fromkeys(links))
            self.log.info('Игра %s: страница %d из %d, предметов %d', game_id, page + 1, pages, len(urls))
            time.sleep(random.uniform(4, 6))

        self.games.save(game_id, list(urls))
        self.log.info('Игра %s собрана. В очередь снайпера её ставит команда: snipe %s', game_id, game_id)
