"""Журнал: что бот делал и что у него не вышло."""

import re
from collections import deque
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from api.common import get_engine
from core.english import ENGLISH
from core.logger import LEVEL_MARKS, LOG_FILE

LINES = 600
PROBLEMS = 3
LEVELS = {mark: level for level, ru in LEVEL_MARKS.items() for mark in (ru, ENGLISH.get(ru, ru))}
LINE = re.compile(rf'(\d\d\.\d\d) (\d\d:\d\d:\d\d) \| (.+?)\s*\| ({"|".join(LEVELS)})?(.*)')

router = APIRouter()


class Entry(BaseModel):
    day: str
    time: str
    source: str
    engine: str | None  # какая часть бота это написала
    level: Literal['info', 'warning', 'error']
    text: str
    details: str = ''  # подробности сбоя


def read_log(count: int = LINES) -> list[Entry]:
    """Последние строки журнала, свежие сверху."""
    if not LOG_FILE.exists():
        return []
    with LOG_FILE.open(encoding='utf-8', errors='replace') as file:
        lines = deque(file, maxlen=count)
    entries: list[Entry] = []
    for line in lines:
        if match := LINE.fullmatch(line.rstrip('\n')):
            day, time, source, mark, text = match.groups()
            entries.append(Entry(day=day, time=time, source=source, engine=get_engine(source), level=LEVELS.get(mark, 'info'), text=text))
        elif entries:
            entries[-1].details += line
    return entries[::-1]


def find_problems() -> list[Entry]:
    """Сбои за последние сутки, о каждом один раз. Предупреждения проходят сами, о них только в журнале."""
    now = datetime.now()
    days = {f'{moment:%d.%m}' for moment in (now, now - timedelta(days=1))}
    found: dict[str, Entry] = {}
    for entry in read_log():
        if entry.day in days and entry.level == 'error':
            found.setdefault(entry.text, entry)
    return list(found.values())[:PROBLEMS]


@router.get('/log')
def get_log():
    return read_log()
