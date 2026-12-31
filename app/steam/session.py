from __future__ import annotations

import logging
import urllib.parse as urlparse
from http import HTTPStatus

import requests

from steam.exceptions import InvalidCredentials
from steam.limiter import RateLimiter
from steam.models import SteamUrl

DEFAULT_PER_MINUTE = 12  # по запросу раз в 5 секунд, чаще Steam начинает блокировать
# Программам с общим именем python-requests Steam на маркете отвечает 429 с первого запроса, поэтому представляемся своим
USER_AGENT = 'market-client/1.0'

log = logging.getLogger('Steam')


class HttpSession(requests.Session):
    """Соблюдает лимит запросов к маркету и не ждёт ответа вечно, если Steam или прокси замолчали."""

    TIMEOUT = 30
    ATTEMPTS = 4
    MARKET_URL = f'{SteamUrl.COMMUNITY_URL}/market'

    def __init__(self, limiter: RateLimiter | None = None) -> None:
        super().__init__()
        self.headers['User-Agent'] = USER_AGENT
        self.limiter = limiter or RateLimiter(DEFAULT_PER_MINUTE)

    def request(self, method: str, url: str, *args, **kwargs) -> requests.Response:
        kwargs.setdefault('timeout', self.TIMEOUT)
        if not url.startswith(self.MARKET_URL):
            return super().request(method, url, *args, **kwargs)

        for _ in range(self.ATTEMPTS):
            self.limiter.wait()
            response = super().request(method, url, *args, **kwargs)
            if response.status_code != HTTPStatus.TOO_MANY_REQUESTS:
                self.limiter.forgive()
                break
            penalty = self.limiter.punish()
            log.warning('Steam просит не частить (429), пауза %d мин', penalty / 60)
            if method != 'GET':  # продажу и заявки сам не повторяем: за время паузы цена устареет
                break
        return response


class SteamSession:
    """Одна HTTP-сессия на весь клиент: cookies, секреты Steam Guard и ключ API."""

    COOKIE_FIELDS = ('name', 'value', 'domain', 'path', 'expires', 'secure')

    def __init__(self, api_key: str = '', limiter: RateLimiter | None = None) -> None:
        self.http = HttpSession(limiter)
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
