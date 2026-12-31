from collections import deque

from fastapi import APIRouter, Request

from core.logger import LOG_FILE
from web.render import render

LINES = 400

router = APIRouter()


@router.get('/logs')
def logs_page(request: Request):
    return render(request, 'logs.html', page='logs')


@router.get('/api/logs')
def read_logs():
    if not LOG_FILE.exists():
        return {'lines': []}
    with LOG_FILE.open(encoding='utf-8', errors='replace') as file:
        return {'lines': [line.rstrip('\n') for line in deque(file, maxlen=LINES)]}
