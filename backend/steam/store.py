from __future__ import annotations

from typing import TYPE_CHECKING

from steam.exceptions import ApiException
from steam.models import SteamUrl
from steam.parsers import get_offers
from steam.schemas import OffersPage

if TYPE_CHECKING:
    from steam.session import SteamSession

WITH_CARDS = 29  # так в магазине отмечены игры с коллекционными карточками
GAMES = 998


class SteamStore:
    """Магазин. Лимит запросов у него свой, маркету он не мешает."""

    PAGE_SIZE = 100

    def __init__(self, session: SteamSession) -> None:
        self.session = session

    def get_discounts(self, start: int) -> OffersPage:
        """Игры и наборы с карточками, которые сейчас продают со скидкой: сначала дешёвые, по сто за раз."""
        params = {
            'query': '', 'start': start, 'count': self.PAGE_SIZE, 'specials': 1, 'category1': GAMES, 'category2': WITH_CARDS,
            'sort_by': 'Price_ASC', 'infinite': 1, 'cc': 'ru', 'l': 'russian',
        }
        response = self.session.http.get(f'{SteamUrl.STORE_URL}/search/results/', params=params)
        if not response.ok:
            raise ApiException('Магазин Steam не отдал список скидок: HTTP %s', response.status_code)
        page = response.json()
        return OffersPage(total=page['total_count'], offers=get_offers(page['results_html']))

    def get_owned_games(self) -> set[str]:
        """Игры, которые на аккаунте уже есть, вместе с бесплатными."""
        params = {
            'access_token': self.session.access_token, 'steamid': self.session.guard['steamid'], 'include_played_free_games': 1,
            'include_free_sub': 1,
        }
        response = self.session.http.get(f'{SteamUrl.API_URL}/IPlayerService/GetOwnedGames/v1/', params=params)
        if not response.ok:
            raise ApiException('Steam не отдал список твоих игр: HTTP %s', response.status_code)
        return {str(game['appid']) for game in response.json()['response'].get('games', [])}
