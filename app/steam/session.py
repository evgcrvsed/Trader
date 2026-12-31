from __future__ import annotations

import urllib.parse as urlparse

import requests

from steam.exceptions import InvalidCredentials
from steam.models import SteamUrl


class HttpSession(requests.Session):
    """Не ждёт ответа вечно, если Steam или прокси замолчали."""

    TIMEOUT = 30

    def request(self, *args, **kwargs) -> requests.Response:
        kwargs.setdefault('timeout', self.TIMEOUT)
        return super().request(*args, **kwargs)


class SteamSession:
    """Одна HTTP-сессия на весь клиент: cookies, секреты Steam Guard и ключ API."""

    COOKIE_FIELDS = ('name', 'value', 'domain', 'path', 'expires', 'secure')

    def __init__(self, api_key: str = '') -> None:
        self.http = HttpSession()
        self.api_key = api_key
        self.guard: dict[str, str] = {}
        self.is_logged_in = False

    @property
    def session_id(self) -> str | None:
        return self.http.cookies.get_dict(domain='steamcommunity.com', path='/').get('sessionid')

    @property
    def access_token(self) -> str:
        login_cookies = [cookie for cookie in self.http.cookies if cookie.name == 'steamLoginSecure']
        parts = urlparse.unquote(login_cookies[0].value).split('||')
        if len(parts) < 2:
            raise ValueError('Access token not found in steamLoginSecure cookie')
        return parts[1]

    def dump_cookies(self) -> list[dict]:
        return [{field: getattr(cookie, field) for field in self.COOKIE_FIELDS} for cookie in self.http.cookies]

    def load_cookies(self, cookies: list[dict]) -> None:
        for cookie in cookies:
            self.http.cookies.set(**cookie)

    def api_call(
        self, method: str, interface: str, api_method: str, version: str, params: dict | None = None,
    ) -> requests.Response:
        url = f'{SteamUrl.API_URL}/{interface}/{api_method}/{version}'
        response = self.http.get(url, params=params) if method == 'GET' else self.http.post(url, data=params)

        if self.is_invalid_api_key(response):
            raise InvalidCredentials('Invalid API key')

        return response

    @staticmethod
    def is_invalid_api_key(response: requests.Response) -> bool:
        msg = 'Access is denied. Retrying will not help. Please verify your <pre>key=</pre> parameter'
        return msg in response.text
