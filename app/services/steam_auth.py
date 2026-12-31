import json
import logging
from pathlib import Path

from steam.client import SteamClient
from steam.exceptions import InvalidCredentials
from steam.schemas import WalletInfo

log = logging.getLogger('Steam')


class SteamAuthService:
    """Вход в Steam. Cookies хранит в файле, чтобы не входить заново при каждом запуске."""

    def __init__(self, client: SteamClient, session_file: Path) -> None:
        self.client = client
        self.session_file = session_file

    def connect(self) -> WalletInfo:
        wallet = self._restore_session() or self._login()
        if wallet is None:
            self.session_file.unlink(missing_ok=True)
            raise InvalidCredentials('вошёл в Steam, но кошелёк не виден')
        return wallet

    def _restore_session(self) -> WalletInfo | None:
        if not self.session_file.exists():
            return None
        self.client.restore_session(json.loads(self.session_file.read_text(encoding='utf-8')))
        wallet = self.client.get_wallet_info()
        if wallet is None:
            log.info('Старый вход больше не действует')
            self.client.session.http.cookies.clear()
        return wallet

    def _login(self) -> WalletInfo | None:
        log.info('Вхожу в аккаунт')
        self.client.login()
        cookies = json.dumps(self.client.session.dump_cookies())
        self.session_file.write_text(cookies, encoding='utf-8')
        return self.client.get_wallet_info()
