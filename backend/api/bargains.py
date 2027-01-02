"""Игры со скидкой, которые окупятся карточками."""

import logging
from datetime import datetime
from typing import Annotated, Self

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from requests.exceptions import RequestException

from api.accounts import connect
from api.common import PAGE_SIZE, Farm, get_page, pick_account
from bots.bargains import BargainBot
from core.language import tr
from core.telegram import IMPORTANT
from domain.bargains import STEAM, Bargain, Card, GameCards, Precision, choose_to_buy, get_usual_price
from domain.links import make_url
from domain.pricing import format_rub
from schemas.bargain import OfferPriceRead, SaleState
from services.bargain import BargainService
from services.card import CardService
from services.deal import DealService
from services.purchase import PurchaseService
from services.settings import SettingsService
from steam.exceptions import ApiException, PurchaseRefused, PurchaseUnclear, TooManyRequests

STORE_URL = 'https://store.steampowered.com'
SORTS = {
    'profit': lambda bargain: bargain.profit,
    'margin': lambda bargain: bargain.margin,
    'price': lambda bargain: -bargain.offer.price,
    'chance': lambda bargain: bargain.chance or 0,
}

log = logging.getLogger(BargainBot.name)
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


class GameChoice(BaseModel):
    id: str  # как в адресе магазина: app/357070 или sub/66335
    price: int  # сколько показывала страница


class PurchaseView(BaseModel):
    """Игра, которую купили ради карточек."""

    id: int
    name: str
    url: str
    image: str
    price: int
    bought_at: datetime
    is_auto: bool
    is_paid: bool
    is_empty: bool  # карточек в ней Steam так и не показал
    dropped: int  # сколько карточек уже выпало
    drops_left: int | None  # сколько ещё выпадет. None — до этой игры бот ещё не дошёл
    sold: int  # сколько карточек продали
    income: int  # и сколько за них пришло


def is_pending(bargain: Bargain, min_profit: int) -> bool:
    """Дальше бот уточняет только тех, у кого есть шанс: примерную цену сверяет с лотами, а лоты с продажами."""
    if bargain.precision is Precision.ROUGH:
        return bargain.has_hope
    return bargain.precision is Precision.LOTS and bargain.profit >= min_profit


@router.get('')
def get_bargains(q: str = '', sort: str = 'profit', is_all: bool = False, page: Annotated[int, Query(ge=1)] = 1):
    account = pick_account()
    if account is None:
        return {'rows': [], 'count': 0, 'page_size': PAGE_SIZE, 'known': 0, 'total': 0, 'good': 0, 'maybe': 0, 'seen_at': None, 'to_buy': [], 'auto_spent': 0}
    service, settings = BargainService(account.id), SettingsService().get_trade().bargains
    bargains, owned, min_profit = service.get_bargains(settings.max_price), service.get_owned(), settings.min_profit
    text = q.strip().lower()
    good = [bargain for bargain in bargains if bargain.is_good(min_profit)]
    sure = [bargain for bargain in good if bargain.precision is Precision.SALES]
    found = [bargain for bargain in (bargains if is_all else good) if text in bargain.offer.name.lower()]
    found.sort(key=SORTS.get(sort, SORTS['profit']), reverse=True)
    found.sort(key=lambda bargain: bargain.precision is not Precision.SALES)  # сначала те, чей заработок проверен
    known, total = service.get_counts(settings.max_price)
    shown = get_page(found, page)
    service.load_cards(shown)
    history = service.get_price_history([bargain.offer.id for bargain in shown])
    return {
        'rows': [BargainView.of(bargain, owned, min_profit, history.get(bargain.offer.id, [])) for bargain in shown],
        'count': len(found),
        'page_size': PAGE_SIZE,
        'known': known,  # про сколько игр уже понятно, окупятся ли они
        'total': total,
        'good': len(sure),  # окупятся точно: цены сверены с продажами
        'maybe': len(good) - len(sure),  # похоже, что окупятся
        'seen_at': SettingsService().get_sale().read_at,
        # Что стоит купить прямо сейчас, если брать всё сразу
        'to_buy': [{'id': bargain.offer.id, 'name': bargain.offer.name, 'price': bargain.offer.price} for bargain in choose_to_buy(sure)],
        'auto_spent': PurchaseService(account.id).get_auto_spent(),  # сколько бот потратил сам за неделю
    }


@router.post('/buy')
def buy(choice: GameChoice, farm: Farm):
    """Покупает одну игру с баланса Steam: владелец нажал «Купить» и видел цену."""
    account = pick_account()
    offer = BargainService(account.id).get_offer(choice.id) if account else None
    if offer is None or offer.price != choice.price:
        raise HTTPException(409, tr('Цена уже другая, обнови страницу'))
    try:
        PurchaseService(account.id).buy(connect(account), offer, is_auto=False)
    except (PurchaseRefused, ApiException, TooManyRequests) as error:
        raise HTTPException(409, str(error)) from None
    except PurchaseUnclear as error:
        log.warning('%s: %s', offer.name, error)
        raise HTTPException(502, tr('%s. Загляни в историю покупок Steam, прежде чем покупать снова', error)) from None
    except RequestException:
        raise HTTPException(502, tr('Нет связи со Steam, игра не куплена')) from None
    log.info('Куплено по твоей просьбе: %s за %s', offer.name, format_rub(offer.price), extra=IMPORTANT)
    farm.wake()
    return {'ok': True}


@router.get('/bought')
def get_bought():
    """Что купили ради карточек и сколько карточки уже принесли."""
    account = pick_account()
    purchases = PurchaseService(account.id).get_all() if account else []
    farmed = {game.app_id: game for game in CardService(account.id).get_all()} if purchases else {}
    sales = DealService().get_card_sales(account.id, {app_id for purchase in purchases for app_id in purchase.app_ids}) if purchases else []
    rows = []
    for purchase in purchases:
        games = [farmed[app_id] for app_id in purchase.app_ids if app_id in farmed]
        sold = [money for app_id, made_at, money in sales if app_id in purchase.app_ids and made_at >= purchase.bought_at]
        rows.append(PurchaseView(
            **purchase.model_dump(exclude={'app_ids', 'offer_id'}), url=f'{STORE_URL}/{purchase.offer_id}',
            dropped=sum(game.dropped for game in games), drops_left=sum(game.drops_left for game in games) if games else None,
            sold=len(sold), income=sum(sold),
        ))
    return {'rows': rows, 'spent': sum(row.price for row in rows if row.is_paid), 'income': sum(row.income for row in rows)}


@router.delete('/bought/{purchase_id}')
def forget_purchase(purchase_id: int):
    """Владелец вернул игру, и деньги за неё пришли обратно."""
    if account := pick_account():
        PurchaseService(account.id).forget(purchase_id)
    return {'ok': True}


@router.post('/restart')
def restart():
    """Прочитать распродажу заново, не дожидаясь срока."""
    SettingsService().save_sale(SaleState())
    return {'ok': True}
