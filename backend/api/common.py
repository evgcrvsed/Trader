"""Общее для всех запросов кабинета: как показать предмет и как объяснить ошибку."""

from collections.abc import Iterable
from typing import Annotated, Any, Self

from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel

from bots.bargains import BargainBot
from bots.buyer import BuyerBot
from bots.canceler import CancelerBot
from bots.cards import CardFarmer
from bots.couriers import CourierBot
from bots.history import HistoryBot
from bots.parser import ParserBot
from bots.runner import NAME
from bots.seller import SellerBot
from core.english import ENGLISH
from core.language import tr
from domain.links import make_url
from schemas.account import AccountRead
from services.account import AccountService
from services.farming import CardManager
from services.market_item import MarketItemService
from services.proxy import ProxyWatch
from services.trading import TradingManager
from steam.models import GameOptions

PAGE_SIZE = 50
ENGINES = {
    SellerBot.name: 'selling', BuyerBot.name: 'buying', ParserBot.name: 'parser', CourierBot.name: 'couriers',
    BargainBot.name: 'bargains', HistoryBot.name: 'deals', CardFarmer.name: 'cards', CancelerBot.name: 'cleaning', NAME: 'bot', '': 'rest',
}
GAME_TITLES = {game.app_id: game.title for game in GameOptions.all()}

MESSAGES = {
    'missing': 'Заполни это поле',
    'string_too_short': 'Заполни это поле',
    'string_pattern_mismatch': 'Проверь формат',
    'int_parsing': 'Нужно целое число',
    'int_from_float': 'Нужно целое число',
    'int_type': 'Нужно целое число',
    'greater_than': 'Должно быть больше нуля',
    'greater_than_equal': 'Не меньше %s',
    'less_than_equal': 'Не больше %s',
}


class ItemView(BaseModel):
    """Предмет в том виде, в каком его показывает кабинет."""

    app_id: str
    name: str
    title: str
    kind: str
    icon: str
    game: str
    url: str

    @classmethod
    def of(cls, app_id: str, name: str, title: str = '', kind: str = '', icon: str = '', listing_id: str | None = None) -> Self:
        return cls(
            app_id=app_id, name=name, title=title or name, kind=kind, icon=icon,
            game=get_game_title(app_id), url=make_url(app_id, name, listing_id),
        )


def get_engine(name: str) -> str | None:
    """Часть бота по её имени в журнале: оно бывает и русским, и английским."""
    return next((engine for known, engine in ENGINES.items() if name in (known, ENGLISH.get(known))), None)


def get_game_title(app_id: str) -> str:
    """Игру не из нашего списка назовёт парсер, если собирал её. У лота, который владелец выставил сам, остаётся номер."""
    return GAME_TITLES.get(app_id) or MarketItemService().get_game(app_id).title or tr('Игра %s', app_id)


def explain_errors(errors: Iterable[dict[str, Any]]) -> dict[str, str]:
    """Ошибки формы: имя поля -> что с ним не так."""
    fields = {}
    for error in errors:
        name = next((str(part) for part in reversed(error['loc']) if isinstance(part, str)), '')
        kind = 'missing' if error.get('input') is None else error['type']  # пустое поле приходит как None
        message = MESSAGES.get(kind) or error['msg'].removeprefix('Value error, ')
        fields[name] = tr(message, *error.get('ctx', {}).values()) if '%s' in message else tr(message)
    return fields


def get_page(rows: list, page: int) -> list:
    """Список мог стать короче, пока его листали, тогда показываем последнюю страницу."""
    last = max((len(rows) - 1) // PAGE_SIZE, 0)
    start = min(page - 1, last) * PAGE_SIZE
    return rows[start:start + PAGE_SIZE]


def get_trading(request: Request) -> TradingManager:
    return request.app.state.trading


def get_farm(request: Request) -> CardManager:
    return request.app.state.cards


def get_watch(request: Request) -> ProxyWatch:
    return request.app.state.proxies


def get_account(account_id: int) -> AccountRead:
    account = AccountService().get(account_id)
    if account is None:
        raise HTTPException(404, tr('Такого аккаунта нет'))
    return account


def pick_account() -> AccountRead | None:
    """Чьи дела показывать: того, кто торгует, а если торговля стоит, то первого."""
    return min(AccountService().get_all(), key=lambda account: (not account.is_trading, account.id), default=None)


Trading = Annotated[TradingManager, Depends(get_trading)]
Farm = Annotated[CardManager, Depends(get_farm)]
Watch = Annotated[ProxyWatch, Depends(get_watch)]
CurrentAccount = Annotated[AccountRead, Depends(get_account)]
