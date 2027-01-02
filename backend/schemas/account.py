from base64 import b64decode
from datetime import datetime
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints, model_validator

from schemas.settings import TradeSettings
from schemas.telegram import TelegramSettings


def check_secret(value: str) -> str:
    try:
        b64decode(value, validate=True)
    except ValueError:
        raise ValueError('это не похоже на секрет из maFile') from None
    return value


Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Secret = Annotated[Text, AfterValidator(check_secret)]
SteamId = Annotated[Text, StringConstraints(pattern=r'^7656\d{13}$')]


class ProxyChoice(BaseModel):
    """В форме прокси выбирают из списка: пусто — без прокси, auto — любой рабочий, иначе номер."""

    model_config = ConfigDict(hide_input_in_errors=True)

    proxy_id: int | None = None
    auto_proxy: bool = False
    direct_fallback: bool = False

    @model_validator(mode='before')
    @classmethod
    def read_choice(cls, data: Any) -> Any:
        choice = data.get('proxy') if isinstance(data, dict) else None
        if choice == 'auto':
            return {**data, 'auto_proxy': True}
        return {**data, 'proxy_id': choice} if choice else data


class AccountCreate(ProxyChoice):
    login: Text
    password: Text
    shared_secret: Secret
    identity_secret: Secret
    steam_id: SteamId


class AccountUpdate(ProxyChoice):
    """Пустой пароль или секрет значит «оставить прежний»."""

    login: Text
    password: Text | None = None
    shared_secret: Secret | None = None
    identity_secret: Secret | None = None
    steam_id: SteamId


class AccountTransfer(BaseModel):
    """Файл переноса: аккаунт целиком, настройки торговли и Telegram."""

    account: AccountCreate
    settings: TradeSettings
    telegram: TelegramSettings | None = None


class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    login: str
    password: str
    shared_secret: str
    identity_secret: str
    steam_id: str
    proxy_id: int | None
    auto_proxy: bool
    direct_fallback: bool
    is_trading: bool
    old_deals_page: int | None
    cookies: str | None
    client_token: str | None
    balance: int | None
    nickname: str
    avatar: str
    checked_at: datetime | None
