"""Игры со скидкой, которые окупятся карточками."""

from datetime import datetime
from typing import Annotated, Self

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from api.accounts import connect
from api.common import PAGE_SIZE, Farm, get_page, pick_account
from core.language import tr
from domain.bargains import STEAM, Bargain, Card, GameCards, Precision, get_usual_price
from domain.links import make_url
from schemas.bargain import OfferPriceRead, SaleState
from services.bargain import BargainService
from services.settings import SettingsService
from steam.exceptions import ApiException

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
            name=game.name or game.cards[0].card.kind,
            size=game.size, drops=game.drops, income=game.income, cards=[CardView.of(card) for card in game.cards],
        )


class BargainView(BaseModel):
    id: str
    name: str
    url: str
    image: str
    price: int
    discount: int
    ends_at: datetime | None  # до какого времени скидка
    prices: list[OfferPriceRead]  # как менялась цена, пока бот за ней следит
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
    def of(cls, bargain: Bargain, owned: set[str], min_profit: int, prices: list[OfferPriceRead]) -> Self:
        offer = bargain.offer
        return cls(
            **offer.model_dump(exclude={'app_ids'}), url=f'{STORE_URL}/{offer.id}', games_count=len(offer.app_ids), prices=prices,
            owned=len(owned.intersection(offer.app_ids)), drops=bargain.drops, income=bargain.income, profit=bargain.profit,
            margin=round(bargain.margin, 1), chance=bargain.chance, precision=bargain.precision, is_pending=is_pending(bargain, min_profit),
            games=[GameView.of(game) for game in bargain.games],
        )


class CartChoice(BaseModel):
    ids: list[str]  # как в адресе магазина: app/357070 или sub/66335


def is_pending(bargain: Bargain, min_profit: int) -> bool:
    """Дальше бот уточняет только тех, у кого есть шанс: примерную цену сверяет с лотами, а лоты с продажами."""
    if bargain.precision is Precision.ROUGH:
        return bargain.has_hope
    return bargain.precision is Precision.LOTS and bargain.profit >= min_profit


@router.get('')
def get_bargains(q: str = '', sort: str = 'profit', is_all: bool = False, page: Annotated[int, Query(ge=1)] = 1):
    account = pick_account()
    if account is None:
        return {'rows': [], 'count': 0, 'page_size': PAGE_SIZE, 'known': 0, 'total': 0, 'good': 0, 'maybe': 0, 'seen_at': None, 'to_buy': [], 'to_buy_price': 0}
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
    history = service.get_price_history([bargain.offer.id for bargain in shown])
    return {
        'rows': [BargainView.of(bargain, owned, min_profit, history.get(bargain.offer.id, [])) for bargain in shown],
        'count': len(found),
        'page_size': PAGE_SIZE,
        'known': known,  # про сколько игр уже понятно, окупятся ли они
        'total': total,
        'good': sure,  # окупятся точно: цены сверены с продажами
        'maybe': len(good) - sure,  # похоже, что окупятся
        'seen_at': SettingsService().get_sale().read_at,
        'to_buy': [bargain.offer.id for bargain in good if bargain.precision is Precision.SALES],  # что стоит купить прямо сейчас
        'to_buy_price': sum(bargain.offer.price for bargain in good if bargain.precision is Precision.SALES),
    }


@router.post('/cart')
def add_to_cart(choice: CartChoice):
    """Кладёт игры в корзину Steam. Оплачивает её владелец сам: деньги кабинет не тратит."""
    account = pick_account()
    packages = BargainService(account.id).get_packages(choice.ids) if account else []
    if not packages:
        raise HTTPException(400, tr('Эту игру в корзину не положить, открой её в магазине'))
    store = connect(account).store
    try:
        cart = store.get_cart()
        if fresh := [package_id for package_id in packages if package_id not in cart.package_ids]:
            cart = store.add_to_cart(fresh)
    except ApiException as error:
        raise HTTPException(502, str(error)) from None
    return {'count': len(cart.lines), 'total': cart.total, 'balance': account.balance}


@router.post('/bought')
def note_purchase(farm: Farm):
    """Владелец оплатил корзину: сразу смотрим, что он купил, и беремся за карточки."""
    if account := pick_account():
        BargainService(account.id).save_owned(connect(account).store.get_owned_games())
        farm.wake()
    return {'ok': True}


@router.post('/restart')
def restart():
    """Прочитать распродажу заново, не дожидаясь срока."""
    SettingsService().save_sale(SaleState())
    return {'ok': True}
