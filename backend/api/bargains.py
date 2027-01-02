"""Игры со скидкой, которые окупятся карточками."""

from typing import Annotated, Self

from fastapi import APIRouter, Query
from pydantic import BaseModel

from api.common import PAGE_SIZE, get_page, pick_account
from domain.bargains import STEAM, Bargain, Card, GameCards, Precision, get_usual_price
from domain.links import make_url
from schemas.bargain import SaleState
from services.bargain import BargainService
from services.settings import SettingsService

STORE_URL = 'https://store.steampowered.com'
SORTS = {
    'profit': lambda bargain: bargain.profit,
    'margin': lambda bargain: bargain.margin,
    'price': lambda bargain: -bargain.offer.price,
    'chance': lambda bargain: bargain.chance or 0,
}

router = APIRouter(prefix='/bargains')


class CardView(BaseModel):
    title: str
    icon: str
    url: str
    price: int  # самый дешёвый лот
    lots: int
    usual_price: int | None  # за сколько её обычно покупают. None — ещё не узнавали или почти не покупают
    sold: int | None  # сколько раз за месяц купили. None — ещё не узнавали
    income: int  # сколько придёт за неё

    @classmethod
    def of(cls, card: Card) -> Self:
        known, item = card.card, card.item
        return cls(
            title=known.title, icon=known.icon, url=make_url(STEAM, known.name), price=known.price, lots=known.lots,
            usual_price=get_usual_price(item) or None if item else None,
            sold=item.sold or 0 if item else None, income=card.income,
        )


class GameView(BaseModel):
    """Игра, из которой выпадут карточки. В наборе их несколько."""

    app_id: str
    name: str
    url: str
    size: int  # сколько карточек в наборе
    drops: int  # и сколько из них выпадет
    income: int
    cards: list[CardView]

    @classmethod
    def of(cls, game: GameCards) -> Self:
        return cls(
            app_id=game.app_id, url=f'{STORE_URL}/app/{game.app_id}',
            name=game.name or game.cards[0].card.kind.removesuffix(' Trading Card'),
            size=game.size, drops=game.drops, income=game.income, cards=[CardView.of(card) for card in game.cards],
        )


class BargainView(BaseModel):
    id: str
    name: str
    url: str
    image: str
    price: int
    discount: int
    games_count: int  # сколько игр в наборе
    owned: int  # сколько из них уже есть
    drops: int
    income: int
    profit: int
    margin: float
    chance: float | None  # вероятность, что карточки окупят цену. None — ещё не известна
    precision: Precision
    is_pending: bool  # бот ещё уточнит цены карточек
    games: list[GameView]

    @classmethod
    def of(cls, bargain: Bargain, owned: set[str], min_profit: int) -> Self:
        offer = bargain.offer
        return cls(
            **offer.model_dump(exclude={'app_ids'}), url=f'{STORE_URL}/{offer.id}', games_count=len(offer.app_ids),
            owned=len(owned.intersection(offer.app_ids)), drops=bargain.drops, income=bargain.income, profit=bargain.profit,
            margin=round(bargain.margin, 1), chance=bargain.chance, precision=bargain.precision, is_pending=is_pending(bargain, min_profit),
            games=[GameView.of(game) for game in bargain.games],
        )


def is_pending(bargain: Bargain, min_profit: int) -> bool:
    """Дальше бот уточняет только тех, у кого есть шанс: примерную цену сверяет с лотами, а лоты с продажами."""
    if bargain.precision is Precision.ROUGH:
        return bargain.has_hope
    return bargain.precision is Precision.LOTS and bargain.profit >= min_profit


@router.get('')
def get_bargains(q: str = '', sort: str = 'profit', is_all: bool = False, page: Annotated[int, Query(ge=1)] = 1):
    account = pick_account()
    if account is None:
        return {'rows': [], 'count': 0, 'page_size': PAGE_SIZE, 'known': 0, 'total': 0, 'good': 0, 'maybe': 0, 'seen_at': None}
    service, settings = BargainService(account.id), SettingsService().get_trade().bargains
    bargains, owned, min_profit = service.get_bargains(settings.max_price), service.get_owned(), settings.min_profit
    text = q.strip().lower()
    good = [bargain for bargain in bargains if bargain.is_good(min_profit)]
    sure = sum(bargain.precision is Precision.SALES for bargain in good)
    found = [bargain for bargain in (bargains if is_all else good) if text in bargain.offer.name.lower()]
    found.sort(key=SORTS.get(sort, SORTS['profit']), reverse=True)
    found.sort(key=lambda bargain: bargain.precision is not Precision.SALES)  # сначала те, чей заработок проверен
    known, total = service.get_counts()
    shown = get_page(found, page)
    service.load_cards(shown)
    return {
        'rows': [BargainView.of(bargain, owned, min_profit) for bargain in shown],
        'count': len(found),
        'page_size': PAGE_SIZE,
        'known': known,  # про сколько игр уже понятно, окупятся ли они
        'total': total,
        'good': sure,  # окупятся точно: цены сверены с продажами
        'maybe': len(good) - sure,  # похоже, что окупятся
        'seen_at': SettingsService().get_sale().read_at,
    }


@router.post('/restart')
def restart():
    """Прочитать распродажу заново, не дожидаясь срока."""
    SettingsService().save_sale(SaleState())
    return {'ok': True}
