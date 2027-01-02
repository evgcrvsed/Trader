from __future__ import annotations

from typing import TYPE_CHECKING

from steam.exceptions import ApiException, InvalidCredentials
from steam.models import SteamUrl
from steam.parsers import get_card_drops, get_steam_id
from steam.schemas import CardDrops
from steam.utils import login_required

if TYPE_CHECKING:
    from steam.session import SteamSession


class SteamCommunity:
    """Профили, друзья и значки."""

    def __init__(self, session: SteamSession) -> None:
        self.session = session

    @login_required
    def get_card_drops(self) -> list[CardDrops]:
        """Игры с карточками и сколько их там ещё выпадет."""
        steam_id, found, page, pages = self.session.guard['steamid'], [], 1, 1
        while page <= pages:
            response = self.session.http.get(f'{SteamUrl.COMMUNITY_URL}/profiles/{steam_id}/badges/', params={'p': page, 'l': 'english'})
            if not response.ok:
                raise ApiException('Steam не отдал страницу значков: HTTP %s', response.status_code)
            if get_steam_id(response.text) != steam_id:  # гостю Steam остаток карточек не показывает
                raise InvalidCredentials('Вход больше не действует')
            rows, pages = get_card_drops(response.text)
            found += rows
            page += 1
        return found

    def get_game_image(self, app_id: str) -> str:
        """Превью игры из магазина. У новых игр адрес не угадать, поэтому спрашиваем. Пусто — магазин игру не показывает."""
        response = self.session.http.get(f'{SteamUrl.STORE_URL}/api/appdetails', params={'appids': app_id, 'filters': 'basic'})
        answer = ((response.json() if response.ok else None) or {}).get(app_id, {})
        return answer['data'].get('capsule_imagev5') or '' if answer.get('success') else ''

    def get_profile(self, steam_id: str) -> dict:
        params = {'steamids': steam_id, 'key': self.session.api_key}
        response = self.session.api_call('GET', 'ISteamUser', 'GetPlayerSummaries', 'v0002', params)
        data = response.json()
        return data['response']['players'][0]

    def get_friend_list(self, steam_id: str, relationship_filter: str = 'all') -> dict:
        params = {'key': self.session.api_key, 'steamid': steam_id, 'relationship': relationship_filter}
        resp = self.session.api_call('GET', 'ISteamUser', 'GetFriendList', 'v1', params)
        data = resp.json()
        return data['friendslist']['friends']
