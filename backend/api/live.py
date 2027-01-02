"""Чем бот занят прямо сейчас, что дальше по очереди и на что ушёл последний час."""

from collections import Counter
from datetime import datetime

from fastapi import APIRouter, Request
from pydantic import BaseModel

from api.common import ENGINES, ItemView, Trading, pick_account
from core.language import tr
from core.live import Step, live
from schemas.market_item import ItemKey
from services.market_item import MarketItemService
from services.proxy import ProxyService
from services.settings import SettingsService

SHOWN = 12  # последних дел и запросов: больше на главной и не помещается

router = APIRouter()


class StepView(BaseModel):
    engine: str
    text: str
    item: ItemView | None
    number: int
    total: int
    at: datetime
    until: datetime | None
    cause: str


class ShiftView(BaseModel):
    engine: str
    started_at: datetime
    ended_at: datetime | None
    items: int


def view(steps: list[Step]) -> list[StepView]:
    """Картинку часто знает не бот, а база парсера."""
    unknown = {ItemKey(step.app_id, step.name) for step in steps if step.name and not step.icon}
    looks = MarketItemService().get_looks(unknown)
    shown = []
    for step in steps:
        title, icon = looks.get(ItemKey(step.app_id, step.name), (step.title, step.icon))
        shown.append(StepView(
            engine=ENGINES[step.bot], text=tr(step.text, *step.values), number=step.number, total=step.total, at=step.at,
            until=step.until, cause=step.cause,
            item=ItemView.of(step.app_id, step.name, title, icon=icon) if step.name else None,
        ))
    return shown


def view_aside() -> StepView | None:
    """Чем заняты гости: они читают маркет через прокси одновременно с торговлей."""
    step = live.aside.step
    return view([step])[0] if step else None


@router.get('/status')
def get_status(request: Request, trading: Trading):
    """Работает ли бот и чем занят: это видно на каждой странице."""
    account, step = pick_account(), live.step
    return {
        'account': account.model_dump(include={'id', 'login', 'nickname', 'avatar', 'balance'}) if account else None,
        'is_on': trading.is_on,
        'step': view([step])[0] if step else None,
        'aside': view_aside(),
        'queue': [ENGINES[name] for name in (*live.queue, *live.aside.queue)],
        'next_round': live.next_round,
        'version': request.app.state.version,
    }


@router.get('/live')
def get_live(trading: Trading):
    step, requests = live.step, live.requests
    return {
        'is_on': trading.is_on,
        'step': view([step])[0] if step else None,
        'aside': view_aside(),
        'steps': view(sorted([*live.steps, *live.aside.steps], key=lambda step: step.at, reverse=True)[:SHOWN]),
        'queue': [ENGINES[name] for name in (*live.queue, *live.aside.queue)],
        'next_round': live.next_round,
        'shifts': [
            ShiftView(engine=ENGINES[shift.bot], started_at=shift.started_at, ended_at=shift.ended_at, items=shift.items)
            for shift in (*live.shifts, *live.aside.shifts)
        ],
        'requests': requests[-SHOWN:],  # последние: кабинет рисует каждый
        'speeds': Counter(request.target for request in requests),  # сколько их было за минуту
        'proxies': len(ProxyService().get_working()),
        'max_speed': SettingsService().get_trade().requests_per_minute,  # столько запросов к маркету в минуту можно
    }
