import re
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, NonNegativeFloat, PositiveInt, ValidationError

from core.logger import set_verbose
from schemas.settings import ParserSettings, SellerSettings, SniperSettings, TradeSettings
from services.settings import SettingsService
from steam.models import GameOptions
from web.render import explain_errors, render

router = APIRouter()

Rubles = Annotated[Decimal, Field(ge=0)]


class SettingsForm(BaseModel):
    """Настройки в том виде, в каком их вводят: цены в рублях."""

    cancel_all_on_start: bool = False
    verbose_logs: bool = False
    requests_per_minute: Annotated[int, Field(ge=1, le=60)]
    sell_every: PositiveInt
    price_lifetime: PositiveInt
    inventory_lifetime: PositiveInt
    seller_is_on: bool = False
    sniper_is_on: bool = False
    seller_games: list[str] = []
    seller_min_price: Rubles | None = None
    seller_ignore_days: PositiveInt
    seller_max_per_item: PositiveInt
    sniper_min_spread: NonNegativeFloat
    sniper_max_buy_price: Annotated[Decimal, Field(gt=0)]
    sniper_cheap_price: Rubles
    sniper_cheap_min_spread: NonNegativeFloat
    sniper_max_buy_orders: PositiveInt
    parser_is_on: bool = False
    parser_couriers: bool = False
    parser_couriers_max_price: Annotated[Decimal, Field(gt=0)]
    parser_couriers_every: PositiveInt
    parser_couriers_buy: bool = False
    parser_couriers_min_margin: PositiveInt
    parser_couriers_per_day: PositiveInt
    parser_max_price: Annotated[Decimal, Field(gt=0)]
    parser_min_price: Rubles
    parser_portion: PositiveInt
    parser_games: Annotated[str, Field(pattern=r'^\s*\d+(\s*,\s*\d+)*\s*$')] = ''

    def to_settings(self) -> TradeSettings:
        return TradeSettings(
            cancel_all_on_start=self.cancel_all_on_start,
            verbose_logs=self.verbose_logs,
            requests_per_minute=self.requests_per_minute,
            sell_every=self.sell_every,
            price_lifetime=self.price_lifetime,
            inventory_lifetime=self.inventory_lifetime,
            seller=SellerSettings(
                is_on=self.seller_is_on,
                games=self.seller_games,
                min_price=None if self.seller_min_price is None else to_kopecks(self.seller_min_price),
                ignore_days=self.seller_ignore_days,
                max_per_item=self.seller_max_per_item,
            ),
            sniper=SniperSettings(
                is_on=self.sniper_is_on,
                min_spread=self.sniper_min_spread,
                max_buy_price=to_kopecks(self.sniper_max_buy_price),
                cheap_price=to_kopecks(self.sniper_cheap_price),
                cheap_min_spread=self.sniper_cheap_min_spread,
                max_buy_orders=self.sniper_max_buy_orders,
            ),
            parser=ParserSettings(
                is_on=self.parser_is_on,
                games=re.findall(r'\d+', self.parser_games),
                max_price=to_kopecks(self.parser_max_price),
                min_price=to_kopecks(self.parser_min_price),
                portion=self.parser_portion,
                couriers=self.parser_couriers,
                couriers_max_price=to_kopecks(self.parser_couriers_max_price),
                couriers_every=self.parser_couriers_every,
                couriers_buy=self.parser_couriers_buy,
                couriers_min_margin=self.parser_couriers_min_margin,
                couriers_per_day=self.parser_couriers_per_day,
            ),
        )


def to_kopecks(rubles: Decimal) -> int:
    return round(rubles * 100)


def to_form_values(settings: TradeSettings) -> dict:
    seller, sniper, parser = settings.seller, settings.sniper, settings.parser
    return {
        'cancel_all_on_start': settings.cancel_all_on_start,
        'verbose_logs': settings.verbose_logs,
        'requests_per_minute': settings.requests_per_minute,
        'sell_every': settings.sell_every,
        'price_lifetime': settings.price_lifetime,
        'inventory_lifetime': settings.inventory_lifetime,
        'seller_is_on': seller.is_on,
        'sniper_is_on': sniper.is_on,
        'seller_games': seller.games,
        'seller_min_price': '' if seller.min_price is None else f'{seller.min_price / 100:g}',
        'seller_ignore_days': seller.ignore_days,
        'seller_max_per_item': seller.max_per_item,
        'sniper_min_spread': f'{sniper.min_spread:g}',
        'sniper_max_buy_price': f'{sniper.max_buy_price / 100:g}',
        'sniper_cheap_price': f'{sniper.cheap_price / 100:g}',
        'sniper_cheap_min_spread': f'{sniper.cheap_min_spread:g}',
        'sniper_max_buy_orders': sniper.max_buy_orders,
        'parser_is_on': parser.is_on,
        'parser_couriers': parser.couriers,
        'parser_couriers_max_price': f'{parser.couriers_max_price / 100:g}',
        'parser_couriers_every': parser.couriers_every,
        'parser_couriers_buy': parser.couriers_buy,
        'parser_couriers_min_margin': parser.couriers_min_margin,
        'parser_couriers_per_day': parser.couriers_per_day,
        'parser_max_price': f'{parser.max_price / 100:g}',
        'parser_min_price': f'{parser.min_price / 100:g}',
        'parser_portion': parser.portion,
        'parser_games': ', '.join(parser.games),
    }


@router.get('/settings')
def settings_page(request: Request):
    values = to_form_values(SettingsService().get_trade())
    return render(request, 'settings.html', page='settings', values=values, games=GameOptions.all(), errors={})


@router.post('/settings')
async def save_settings(request: Request):
    form = await request.form()
    values = {name: value for name, value in form.items() if value != ''} | {'seller_games': form.getlist('seller_games')}
    errors = {}
    try:
        settings = SettingsForm.model_validate(values).to_settings()
    except ValidationError as error:
        errors = explain_errors(error)
    else:
        SettingsService().save_trade(settings)
        set_verbose(settings.verbose_logs)
        values = to_form_values(settings)

    context = {'page': 'settings', 'values': values, 'games': GameOptions.all(), 'errors': errors, 'saved': not errors}
    return render(request, 'settings.html', status_code=400 if errors else 200, **context)
