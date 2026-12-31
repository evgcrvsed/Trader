from bots.base import BaseBot
from domain.links import make_url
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

        names: dict[str, None] = {}
        for page in range(pages):
            found = self.steam.market.search(game_id, start=page * SEARCH_PAGE_SIZE)
            names.update(dict.fromkeys(found))
            self.log.info('Игра %s: страница %d из %d, предметов %d', game_id, page + 1, pages, len(names))
            if len(found) < SEARCH_PAGE_SIZE:
                break

        self.games.save(game_id, [make_url(game_id, name) for name in names])
        self.log.info('Игра %s собрана. В очередь снайпера её ставит команда: snipe %s', game_id, game_id)
