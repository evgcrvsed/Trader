from __future__ import annotations

import re
from decimal import Decimal
from http import HTTPStatus

from steam import guard
from steam.community import SteamCommunity
from steam.confirmations import ConfirmationExecutor
from steam.exceptions import ApiException, InvalidCredentials
from steam.login import LoginExecutor
from steam.limiter import RateLimiter
from steam.market import SteamMarket
from steam.models import Game, SteamUrl
from steam.parsers import get_persona, get_wallet_info_from_html, merge_items_with_descriptions_from_inventory
from steam.schemas import InventoryItem, WalletInfo
from steam.session import SteamSession
from steam.store import SteamStore
from steam.trades import SteamTrades
from steam.utils import login_required, ping_proxy


class SteamClient:
    """Вход, кошелёк и инвентарь. Остальное разложено по market, confirmations, trades и community."""

    def __init__(
        self,
        username: str | None = None,
        password: str | None = None,
        steam_guard: str | dict | None = None,
        api_key: str = '',
        limiter: RateLimiter | None = None,
        login_cookies: dict | None = None,
        proxies: dict | None = None,
    ) -> None:
        self.username = username
        self._password = password
        self.nickname = self.avatar = ''  # узнаём вместе с балансом

        self.session = SteamSession(api_key, limiter)
        self.confirmations = ConfirmationExecutor(self.session)
        self.market = SteamMarket(self.session)
        self.trades = SteamTrades(self.session, self.confirmations)
        self.community = SteamCommunity(self.session)
        self.store = SteamStore(self.session)

        if steam_guard is not None:
            self.session.guard = steam_guard if isinstance(steam_guard, dict) else guard.load_steam_guard(steam_guard)
        if proxies:
            self.set_proxies(proxies)
        if login_cookies:
            self.set_login_cookies(login_cookies)

    def set_proxies(self, proxies: dict) -> dict:
        if not isinstance(proxies, dict):
            raise TypeError(
                'Proxy must be a dict. Example: '
                r'\{"http": "http://login:password@host:port"\, "https": "http://login:password@host:port"\}',
            )

        if ping_proxy(proxies):
            self.session.http.proxies.update(proxies)

        return proxies

    def set_login_cookies(self, cookies: dict) -> None:
        self.session.http.cookies.update(cookies)
        self.session.is_logged_in = True
        if not self.session.guard:
            self.session.guard = {'steamid': str(self.get_steam_id())}

    def restore_session(self, cookies: list[dict]) -> None:
        self.session.load_cookies(cookies)
        self.session.is_logged_in = True

    def renew_session(self) -> None:
        """Вход живёт сутки, но ещё полгода его можно продлевать без пароля. Так же поступает и сам сайт."""
        self.session.http.get(f'{SteamUrl.LOGIN_URL}/jwt/refresh', params={'redir': SteamUrl.COMMUNITY_URL})

    def login(self) -> None:
        if not (self.username and self._password and self.session.guard):
            raise InvalidCredentials('Для входа нужны логин, пароль и данные Steam Guard')

        self.session.http.cookies.set('steamRememberLogin', 'true')
        LoginExecutor(self.username, self._password, self.session.guard['shared_secret'], self.session.http).login()
        self.session.is_logged_in = True

        if self.session.guard.get('steamid') is None:
            self.session.guard['steamid'] = str(self.get_steam_id())

    @login_required
    def logout(self) -> None:
        url = f'{SteamUrl.COMMUNITY_URL}/login/logout/'
        data = {'sessionid': self.session.session_id}
        self.session.http.post(url, data=data)

        if self.is_session_alive():
            raise Exception('Logout unsuccessful')

        self.session.is_logged_in = False

    def __enter__(self):
        self.login()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.logout()

    @login_required
    def is_session_alive(self) -> bool:
        main_page_response = self.session.http.get(SteamUrl.COMMUNITY_URL)
        return self.username.lower() in main_page_response.text.lower()

    @login_required
    def get_steam_id(self) -> int:
        response = self.session.http.get(SteamUrl.COMMUNITY_URL)
        if steam_id := re.search(r'g_steamID = "(\d+)";', response.text):
            return int(steam_id.group(1))
        raise ValueError(f'Invalid steam_id: {steam_id}')

    @login_required
    def get_wallet_info(self) -> WalletInfo | None:
        """None — Steam не показал кошелёк, то есть вход больше не действует."""
        page = self._load_wallet()
        if page is None or page.get('success') is False:  # вторым Steam отвечает, когда вход просрочен
            return None
        wallet = WalletInfo.model_validate(page)
        self.market.currency = wallet.currency
        return wallet

    @login_required
    def get_wallet_balance(self, convert_to_decimal: bool = True, on_hold: bool = False) -> str | Decimal:
        """If convert_to_decimal = False, the price will be returned WITHOUT a decimal point."""
        wallet = self._load_wallet()
        if wallet is None:
            raise Exception('Unable to get wallet balance string match')
        balance = wallet['wallet_delayed_balance' if on_hold else 'wallet_balance']
        return Decimal(balance) / 100 if convert_to_decimal else balance

    def _load_wallet(self) -> dict | None:
        """С новой страницы маркета Steam убрал данные о комиссии, на странице инвентаря они остались."""
        response = self.session.http.get(f'{SteamUrl.COMMUNITY_URL}/profiles/{self.session.guard["steamid"]}/inventory')
        if response.status_code != HTTPStatus.OK:
            raise ApiException('Steam не отдал страницу инвентаря: HTTP %s', response.status_code)
        self.nickname, self.avatar = get_persona(response.text)
        return get_wallet_info_from_html(response.text)

    @login_required
    def get_my_inventory(self, game: Game) -> list[InventoryItem]:
        items = self.get_partner_inventory(self.session.guard['steamid'], game)
        return [InventoryItem.model_validate(item) for item in items.values()]

    @login_required
    def get_partner_inventory(self, partner_steam_id: str, game: Game, merge: bool = True, count: int = 2000) -> dict:
        url = '/'.join([SteamUrl.COMMUNITY_URL, 'inventory', str(partner_steam_id), game.app_id, game.context_id])
        params = {'l': 'english', 'count': count}
        inventory: dict = {}

        while True:
            response = self.session.http.get(url, params=params)
            try:
                page = response.json()
            except ValueError:
                page = None
            if not page or page.get('success') != 1:  # на лимите Steam отдаёт null
                raise ApiException('Steam не отдал инвентарь %s: HTTP %s', game.title, response.status_code)

            if not inventory:
                inventory = page.copy()
            else:
                inventory['assets'] += page['assets']
                inventory['descriptions'] += page['descriptions']

            if not page.get('more_items'):
                break
            params['start_assetid'] = page['last_assetid']

        return merge_items_with_descriptions_from_inventory(inventory, game) if merge else inventory
