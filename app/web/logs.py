from collections import deque

from fastapi import APIRouter, Request
from pydantic import ValidationError

from core.logger import LOG_FILE, set_telegram
from core.telegram import TelegramError, send
from schemas.telegram import TelegramSettings
from services.settings import SettingsService
from web.render import render

LINES = 400

router = APIRouter()


def render_page(request: Request, note: str = '', kind: str = ''):
    return render(
        request, 'logs.html', page='logs', telegram=SettingsService().get_telegram(), note=note, kind=kind,
        status_code=400 if kind == 'bad' else 200,
    )


@router.get('/logs')
def logs_page(request: Request):
    return render_page(request)


@router.post('/logs/telegram')
async def save_telegram(request: Request):
    """Сохраняет, только если пробное сообщение дошло. Пустой токен значит «оставить прежний»."""
    form = await request.form()
    service = SettingsService()
    if form.get('action') == 'off':
        service.save_telegram(None)
        set_telegram(None)
        return render_page(request, 'Больше не присылаю', 'good')

    saved = service.get_telegram()
    token = form.get('token') or (saved.token if saved else '')
    try:
        settings = TelegramSettings(token=token, chat_id=form.get('chat_id', ''))
        send(settings, 'Trader подключён. Сюда будут приходить продажи, запуск, остановка и ошибки.')
    except ValidationError:
        return render_page(request, 'Проверь токен и номер чата: они не похожи на настоящие', 'bad')
    except TelegramError as error:
        return render_page(request, str(error), 'bad')
    service.save_telegram(settings)
    set_telegram(settings)
    return render_page(request, 'Готово, пробное сообщение отправлено', 'good')


@router.get('/api/logs')
def read_logs():
    if not LOG_FILE.exists():
        return {'lines': []}
    with LOG_FILE.open(encoding='utf-8', errors='replace') as file:
        return {'lines': [line.rstrip('\n') for line in deque(file, maxlen=LINES)]}
