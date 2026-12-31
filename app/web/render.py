from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from domain.links import make_url
from domain.pricing import format_rub

WEB_DIR = Path(__file__).resolve().parent

templates = Jinja2Templates(directory=WEB_DIR / 'templates')
templates.env.globals['market_url'] = make_url
templates.env.filters['rub'] = format_rub
templates.env.filters['local_time'] = lambda moment: moment.astimezone().strftime('%d.%m %H:%M')
templates.env.filters['local_date'] = lambda moment: moment.astimezone().strftime('%d.%m.%Y')

MESSAGES = {
    'missing': 'заполни это поле',
    'string_too_short': 'заполни это поле',
    'string_pattern_mismatch': 'проверь формат',
    'int_parsing': 'нужно целое число',
    'decimal_parsing': 'нужно число',
    'float_parsing': 'нужно число',
    'greater_than': 'должно быть больше нуля',
    'greater_than_equal': 'слишком мало',
    'less_than_equal': 'слишком много',
}


def render(request: Request, template: str, status_code: int = 200, **context) -> HTMLResponse:
    return templates.TemplateResponse(request, template, context, status_code=status_code)


def explain_errors(error: ValidationError) -> dict[str, str]:
    """Ошибки формы: имя поля -> что с ним не так."""
    return {
        str(item['loc'][0]): MESSAGES.get(item['type'], item['msg'].removeprefix('Value error, '))
        for item in error.errors()
    }
