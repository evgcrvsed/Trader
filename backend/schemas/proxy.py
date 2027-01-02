from datetime import datetime
from typing import Self
from urllib.parse import quote, unquote, urlsplit

from pydantic import BaseModel, ConfigDict

SCHEMES = ('http', 'https', 'socks5', 'socks5h')


def normalize_proxy(line: str) -> str:
    """Приводит к виду http://логин:пароль@host:port. Понимает и host:port:логин:пароль, и те же части через пробел."""
    value = line.strip()
    if '://' not in value:
        parts = value.split()
        if len(parts) == 1:
            parts = value.split(':')
            if len(parts) == 4:
                parts = [':'.join(parts[:2]), *parts[2:]]
            else:
                parts = [value]
        if len(parts) == 3:
            address, user, password = parts
            value = f'{quote(user, safe="")}:{quote(password, safe="")}@{address}'
        value = f'http://{value}'

    try:
        url = urlsplit(value)
        is_correct = url.scheme in SCHEMES and url.hostname and url.port and ' ' not in value
    except ValueError:
        is_correct = False
    if not is_correct:
        raise ValueError('нужен вид host:port:логин:пароль')
    return value


class ProxyCheck(BaseModel):
    is_working: bool
    latency: int | None = None
    error: str | None = None


class ProxyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    url: str
    is_working: bool | None
    latency: int | None
    error: str | None
    checked_at: datetime | None
    refused_until: datetime | None = None  # Steam не дал страницу и просил подождать. Пусто — даёт

    @property
    def label(self) -> str:
        """Адрес без логина и пароля."""
        url = urlsplit(self.url)
        return f'{url.hostname}:{url.port}'

    @property
    def as_line(self) -> str:
        """Строка для списка, который правит пользователь."""
        url = urlsplit(self.url)
        if url.scheme != 'http':
            return self.url
        if not url.username:
            return self.label
        return f'{self.label}:{unquote(url.username)}:{unquote(url.password or "")}'

    def with_scheme(self, scheme: str) -> Self:
        return self.model_copy(update={'url': f'{scheme}://{self.url.split("://", 1)[1]}'})
