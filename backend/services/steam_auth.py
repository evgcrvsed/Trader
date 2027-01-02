import json
import logging
import threading
from urllib.parse import urlsplit

from requests import Response

from core.live import live
from schemas.account import AccountRead
from schemas.proxy import ProxyRead
from services.account import AccountService
from services.proxy import ProxyService
from steam.client import SteamClient
from steam.connection import SteamConnection
from steam.exceptions import InvalidCredentials, ProxyConnectionError
from steam.limiter import RateLimiter
from steam.schemas import WalletInfo

log = logging.getLogger('Steam')
# Куда ушёл запрос, по адресу. Всё остальное — вход и страницы профиля
TARGETS = {
    'steamcommunity.com/market': 'market', 'steamcommunity.com/inventory/': 'inventory', 'steamcommunity.com/mobileconf/': 'guard',
    'store.steampowered.com/': 'store',
}


class SteamAuthService:
    """Вход в Steam. Cookies хранятся в базе, чтобы не входить заново при каждом запуске."""

    _lock = threading.Lock()  # код Steam Guard одноразовый: двое сразу с одним и тем же не войдут

    def __init__(self) -> None:
        self.accounts = AccountService()
        self.proxies = ProxyService()

    def connect(self, account: AccountRead, limiter: RateLimiter | None = None) -> tuple[SteamClient, WalletInfo]:
        with self._lock:
            return self._connect(self.accounts.get(account.id) or account, limiter)  # пока ждали своей очереди, мог войти другой

    def _connect(self, account: AccountRead, limiter: RateLimiter | None) -> tuple[SteamClient, WalletInfo]:
        proxy = self._pick_proxy(account)
        client = SteamClient(
            username=account.login,
            password=account.password,
            steam_guard={
                'steamid': account.steam_id,
                'shared_secret': account.shared_secret,
                'identity_secret': account.identity_secret,
            },
            limiter=limiter,
            proxies={'http': proxy.url, 'https': proxy.url} if proxy else None,
        )
        client.session.http.hooks['response'].append(note_response)
        wallet = self._restore(client, account) or self._login(client, account)
        self._save_session(client, account, wallet.balance)
        return client, wallet

    def get_connection(self, account: AccountRead) -> SteamConnection:
        """Подключение, каким пользуется клиент Steam. Откроет его тот, кому оно нужно."""
        proxy = self._pick_proxy(account)
        return SteamConnection(
            account.login, account.password, account.steam_id, account.shared_secret, account.client_token,
            lambda token: self.accounts.save_client_token(account.id, token), proxy.url if proxy else None,
        )

    def _save_session(self, client: SteamClient, account: AccountRead, balance: int | None = None) -> None:
        cookies = json.dumps(client.session.dump_cookies())
        self.accounts.save_login(account.id, cookies, balance, client.nickname, client.avatar)

    def _pick_proxy(self, account: AccountRead) -> ProxyRead | None:
        """Аккаунт держится за один прокси и меняет его, только если тот не отвечает. Без прокси сам не выходит."""
        if not account.proxy_id and not account.auto_proxy:
            return None

        taken = {other.proxy_id for other in self.accounts.get_all() if other.id != account.id}
        proxies = [proxy for proxy in self.proxies.get_all() if account.auto_proxy or proxy.id == account.proxy_id]
        proxies.sort(key=lambda proxy: (proxy.id != account.proxy_id, proxy.id in taken, proxy.is_working is False))

        for proxy in proxies:
            if self.proxies.check(proxy).is_working:
                if proxy.id != account.proxy_id:
                    self.accounts.set_proxy(account.id, proxy.id)
                    log.info('%s: теперь ходит через прокси %s', account.login, proxy.label)
                return self.proxies.get(proxy.id)
        if account.direct_fallback:
            log.warning('%s: прокси не отвечают, работаю напрямую', account.login)
            return None
        raise ProxyConnectionError('ни один прокси не работает' if account.auto_proxy else 'прокси не работает')

    @staticmethod
    def _restore(client: SteamClient, account: AccountRead) -> WalletInfo | None:
        if not account.cookies:
            return None
        client.restore_session(json.loads(account.cookies))
        wallet = client.get_wallet_info()
        if wallet is None:
            client.renew_session()
            wallet = client.get_wallet_info()
        if wallet is None:
            log.info('%s: старый вход больше не действует', account.login)
            client.session.http.cookies.clear()
        return wallet

    def _login(self, client: SteamClient, account: AccountRead) -> WalletInfo:
        log.info('%s: вхожу в аккаунт', account.login)
        client.login()
        self._save_session(client, account)  # сразу: дальше может помешать лимит, а вход уже удался
        wallet = client.get_wallet_info()
        if wallet is None:
            self.accounts.save_login(account.id, cookies=None)
            raise InvalidCredentials('вошёл в Steam, но кошелёк не виден')
        return wallet


def note_response(response: Response, **_) -> None:
    """Показывает кабинету, куда бот ходит и как быстро ему отвечают."""
    url = urlsplit(response.url)
    target = next((target for start, target in TARGETS.items() if f'{url.hostname}{url.path}'.startswith(start)), 'account')
    live.note_request(target, response.ok, response.elapsed.total_seconds())
