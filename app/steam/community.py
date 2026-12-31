from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from steam.session import SteamSession


class SteamCommunity:
    """Профили и друзья. Торговый бот ими пока не пользуется."""

    def __init__(self, session: SteamSession) -> None:
        self.session = session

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
