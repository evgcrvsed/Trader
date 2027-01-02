from datetime import UTC, datetime
from time import time

from db.session import get_db
from models import Account
from repositories.account import AccountRepository
from schemas.account import AccountCreate, AccountRead, AccountUpdate
from steam.guard import generate_one_time_code

CODE_LIFETIME = 30


class LoginTaken(Exception):
    pass


class AccountService:
    def get_all(self) -> list[AccountRead]:
        with get_db() as session:
            return [AccountRead.model_validate(account) for account in AccountRepository(session).get_sorted()]

    def get(self, account_id: int) -> AccountRead | None:
        with get_db() as session:
            account = AccountRepository(session).get_by_id(account_id)
            return AccountRead.model_validate(account) if account else None

    def create(self, data: AccountCreate) -> int:
        with get_db() as session:
            repo = AccountRepository(session)
            if repo.get_by_login(data.login):
                raise LoginTaken(data.login)
            account = repo.add(Account(**data.model_dump()))
            session.flush()
            return account.id

    def update(self, account_id: int, data: AccountUpdate) -> None:
        with get_db() as session:
            repo = AccountRepository(session)
            other = repo.get_by_login(data.login)
            if other and other.id != account_id:
                raise LoginTaken(data.login)

            account = repo.get_by_id(account_id)
            if account.auto_proxy and data.auto_proxy:
                data.proxy_id = account.proxy_id
            for name, value in data.model_dump().items():
                if value is not None or name == 'proxy_id':
                    setattr(account, name, value)
            account.cookies = account.client_token = None  # сменились данные или прокси: входим заново

    def delete(self, account_id: int) -> None:
        with get_db() as session:
            repo = AccountRepository(session)
            if account := repo.get_by_id(account_id):
                repo.delete(account)

    def save_login(
        self, account_id: int, cookies: str | None, balance: int | None = None, nickname: str = '', avatar: str = '',
    ) -> None:
        with get_db() as session:
            account = AccountRepository(session).get_by_id(account_id)
            account.cookies = cookies
            account.checked_at = datetime.now(UTC)
            if balance is not None:
                account.balance = balance
            if nickname:
                account.nickname, account.avatar = nickname, avatar

    def save_balance(self, account_id: int, balance: int) -> None:
        with get_db() as session:
            AccountRepository(session).get_by_id(account_id).balance = balance

    def save_client_token(self, account_id: int, token: str | None) -> None:
        with get_db() as session:
            AccountRepository(session).get_by_id(account_id).client_token = token

    def set_trading(self, account_id: int, is_trading: bool) -> None:
        with get_db() as session:
            AccountRepository(session).get_by_id(account_id).is_trading = is_trading

    def set_old_deals_page(self, account_id: int, page: int | None) -> None:
        with get_db() as session:
            AccountRepository(session).get_by_id(account_id).old_deals_page = page

    def set_proxy(self, account_id: int, proxy_id: int) -> None:
        with get_db() as session:
            AccountRepository(session).get_by_id(account_id).proxy_id = proxy_id

    @staticmethod
    def get_guard_code(account: AccountRead) -> tuple[str, int]:
        """Код Steam Guard и сколько секунд он ещё действует."""
        now = int(time())
        return generate_one_time_code(account.shared_secret, now), CODE_LIFETIME - now % CODE_LIFETIME
