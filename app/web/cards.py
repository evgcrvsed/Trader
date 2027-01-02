from fastapi import APIRouter, Request
from pydantic import BaseModel

from domain.cards import can_refund, is_aside
from schemas.settings import CardSettings
from services.card import CardService
from services.settings import SettingsService
from web.render import render

router = APIRouter()


class CardForm(BaseModel):
    """Снятых галочек в форме просто нет."""

    is_on: bool = False
    keep_refunds: bool = False


@router.get('/cards')
def cards_page(request: Request, saved: bool = False):
    settings = SettingsService().get_trade().cards
    farm = request.app.state.cards
    account = farm.pick_account()
    games = CardService(account.id).get_all() if account else []
    waiting = [game for game in games if game.drops_left]
    return render(
        request, 'cards.html', page='cards', values=settings, saved=saved, has_account=account is not None,
        activity=farm.activity, playing=farm.playing, games=waiting, left=sum(game.drops_left for game in waiting),
        dropped=sum(game.dropped for game in games),
        aside={game.app_id for game in waiting if is_aside(game)},
        kept={game.app_id for game in waiting if settings.keep_refunds and can_refund(game)},
    )


@router.post('/cards')
async def save_card_settings(request: Request):
    cards = CardForm.model_validate(dict(await request.form()))
    settings = SettingsService().get_trade()
    settings.cards = CardSettings(**cards.model_dump())
    SettingsService().save_trade(settings)
    request.app.state.cards.wake()  # чтобы выключатель действовал сразу
    return cards_page(request, saved=True)
