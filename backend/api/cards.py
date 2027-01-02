from datetime import datetime
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from api.common import Farm
from domain.cards import READY_HOURS, can_play, can_refund, is_aside
from schemas.card import CardGameRead
from services.card import CardService
from services.settings import SettingsService

STORE_URL = 'https://store.steampowered.com/app'

router = APIRouter(prefix='/cards')


class CardGameView(BaseModel):
    app_id: str
    name: str
    url: str
    image: str
    drops_left: int
    dropped: int
    hours: float
    # playing — выбиваем прямо сейчас, waiting — ждёт очереди, refund — ещё можно вернуть деньги, aside — карточки не падали
    state: Literal['playing', 'waiting', 'refund', 'off', 'aside', 'done']
    until: datetime | None  # до какого времени не трогаем
    loses_refund: bool  # начнём — и деньги за игру уже не вернуть
    is_allowed: bool | None  # что решил владелец. None — решает бот


class Choice(BaseModel):
    is_allowed: bool


def get_state(game: CardGameRead, playing: set[str], keep_refunds: bool) -> str:
    if not game.drops_left:
        return 'done'
    if game.app_id in playing:
        return 'playing'
    if can_play(game, keep_refunds):
        return 'waiting'
    if game.is_allowed is False:
        return 'off'
    return 'aside' if is_aside(game) else 'refund'


@router.get('')
def get_cards(farm: Farm):
    settings, account, farmer = SettingsService().get_trade().cards, farm.pick_account(), farm.farmer
    playing = {game.app_id for game in farmer.playing} if farmer else set()
    played = farmer.get_hours() if farmer else {}
    games = CardService(account.id).get_all() if account else []
    rows = []
    for game in games:
        state = get_state(game, playing, settings.keep_refunds)
        rows.append(CardGameView(
            app_id=game.app_id, name=game.name, url=f'{STORE_URL}/{game.app_id}', image=game.image or '', drops_left=game.drops_left,
            dropped=game.dropped, hours=max(game.hours, played.get(game.app_id, 0)), state=state,
            until={'refund': game.refund_until, 'aside': game.skip_until}.get(state), loses_refund=can_refund(game),
            is_allowed=game.is_allowed,
        ))
    last = max((game for game in games if game.dropped_at), key=lambda game: game.dropped_at, default=None)
    return {
        'is_on': settings.is_on,
        'activity': farm.activity,
        'cause': farm.cause,
        'last_drop': {'name': last.name, 'at': last.dropped_at} if last else None,
        'playing_since': farmer.playing_since if playing else None,
        'next_look': farmer.next_look if playing else None,
        'ready_hours': READY_HOURS,  # раньше карточки могут и не выпадать
        'left': sum(game.drops_left for game in games),
        'dropped': sum(game.dropped for game in games),
        'games': rows,
    }


@router.put('/{app_id}')
def choose_game(farm: Farm, app_id: str, choice: Choice):
    """Владелец сам решает, выбивать ли карточки в этой игре."""
    if account := farm.pick_account():
        CardService(account.id).choose(app_id, choice.is_allowed)
        farm.wake()
    return get_cards(farm)
