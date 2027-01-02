from __future__ import annotations

import logging
import socket
import urllib.parse as urlparse
from base64 import b64encode
from http import HTTPStatus

import requests
from requests.adapters import HTTPAdapter

from steam.exceptions import InvalidCredentials, TooManyRequests
from steam.limiter import RateLimiter
from steam.models import SteamUrl

DEFAULT_PER_MINUTE = 12  # по запросу раз в 5 секунд, чаще Steam начинает блокировать
QUICK_PER_MINUTE = 120  # ставить и снимать заявки владельцу Steam разрешал и раз в полсекунды
# Программам с общим именем python-requests Steam на маркете отвечает 429 с первого запроса, поэтому представляемся своим
USER_AGENT = 'market-client/1.0'

log = logging.getLogger('Steam')


class ProxyAdapter(HTTPAdapter):
    """Просит прокси соединить со Steam так, чтобы этого не понял VPN на компьютере.

    VPN заглядывает в запрос, видит в строке Host адрес Steam и отправляет его мимо прокси. Поэтому пишем туда сам прокси.
    """

    def proxy_headers(self, proxy: str) -> dict[str, str]:
        return super().proxy_headers(proxy) | {'Host': urlparse.urlsplit(proxy).netloc.rpartition('@')[2]}


def open_tunnel(proxy: str, host: str, port: int, timeout: float) -> socket.socket:
    """Соединение с host через HTTP-прокси. В строке Host, как и у ProxyAdapter, сам прокси."""
    url = urlparse.urlsplit(proxy)
    lines = [f'CONNECT {host}:{port} HTTP/1.1', f'Host: {url.hostname}:{url.port}']
    if url.username:
        login = f'{urlparse.unquote(url.username)}:{urlparse.unquote(url.password or "")}'
        lines.append(f'Proxy-Authorization: Basic {b64encode(login.encode()).decode()}')
    tunnel = socket.create_connection((url.hostname, url.port), timeout)
    try:
        tunnel.sendall('\r\n'.join([*lines, '', '']).encode())
        answer = b''
        while b'\r\n\r\n' not in answer and (part := tunnel.recv(1024)):
            answer += part
        if b' 200' not in answer.partition(b'\r\n')[0]:
            raise ConnectionError
    except OSError:
        tunnel.close()
        raise
    return tunnel


class HttpSession(requests.Session):
    """Соблюдает лимит запросов к маркету и не ждёт ответа вечно, если Steam или прокси замолчали."""

    TIMEOUT = 30
    MARKET_URL = f'{SteamUrl.COMMUNITY_URL}/market'
    # У них лимит свой, остальному маркету он не мешает
    OWN_LIMITS = (f'{SteamUrl.COMMUNITY_URL}/inventory/', SteamUrl.STORE_URL, SteamUrl.API_URL, SteamUrl.CHECKOUT_URL, f'{MARKET_URL}/priceoverview')

    def __init__(self, limiter: RateLimiter | None = None) -> None:
        super().__init__()
        self.headers['User-Agent'] = USER_AGENT
        self.mount('https://', ProxyAdapter())
        self.limiter = limiter or RateLimiter(DEFAULT_PER_MINUTE)
        self.quick_limiter = RateLimiter(QUICK_PER_MINUTE, self.limiter.pause, address=f'{self.limiter.address} quick')

    def request(self, method: str, url: str, *args, is_quick: bool = False, **kwargs) -> requests.Response:
        """is_quick — такие запросы Steam разрешает слать чаще остальных."""
        kwargs.setdefault('timeout', self.TIMEOUT)
        if is_quick:
            self.limiter.sit_out()
            self.quick_limiter.wait()
        elif url.startswith(self.MARKET_URL):
            self.limiter.wait()
        response = super().request(method, url, *args, **kwargs)
        if response.status_code == HTTPStatus.TOO_MANY_REQUESTS:
            if not url.startswith(self.OWN_LIMITS):
                self.limiter.punish()  # паузу выдержит следующий запрос к маркету
                if not self.limiter.address:  # прокси много, и когда отдыхает один, работают остальные
                    log.warning('Steam просит не частить (429), молчу %d мин', self.limiter.PENALTY / 60)
            raise TooManyRequests('Steam просит не частить (429)')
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
        login_cookies.sort(key=lambda cookie: 'steamcommunity' not in cookie.domain)  # у страницы оплаты он свой, для других она не годится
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
