"""Важное из лога приходит в Telegram: продажи, запуск, остановка и ошибки."""

import logging
import time
from collections import deque
from datetime import datetime
from threading import Thread

import requests

from core.language import TranslatedError
from core.live import live
from schemas.telegram import TelegramSettings

REASONS = {
    400: 'Telegram не нашёл этот чат. Проверь номер и добавь туда бота',
    401: 'Telegram не узнал токен',
    403: 'Бот не может писать в этот чат: добавь его туда или дай ему права',
    404: 'Telegram не узнал токен',
    429: 'Telegram просит подождать, попробуй через минуту',
}


IMPORTANT = {'is_important': True}  # log.info(..., extra=IMPORTANT) — прислать в Telegram, а не только записать в лог


class TelegramError(TranslatedError):
    pass


def send(settings: TelegramSettings, text: str) -> None:
    """Текст ошибок requests содержит токен, поэтому наружу отдаём только свои слова."""
    message = {'chat_id': settings.chat_id, 'text': text}
    try:
        response = requests.post(f'https://api.telegram.org/bot{settings.token}/sendMessage', json=message, timeout=10)
    except requests.RequestException:
        raise TelegramError('До Telegram не достучаться с этого компьютера') from None
    live.note_request('telegram', response.ok, response.elapsed.total_seconds())
    if not response.ok:
        if reason := REASONS.get(response.status_code):
            raise TelegramError(reason)
        raise TelegramError('Telegram ответил %s', response.status_code)


class TelegramHandler(logging.Handler):
    """Отправляет важное пачками, потому что частых сообщений Telegram не любит."""

    PERIOD = 15
    MAX_LINES = 300
    MAX_LINE = 500
    MAX_MESSAGE = 4000
    REPEAT_PAUSE = 6 * 60 * 60  # об одной и той же беде чаще не пишем: в журнале она и так есть

    def __init__(self) -> None:
        super().__init__(logging.INFO)
        self.settings: TelegramSettings | None = None
        self._lines: deque[str] = deque(maxlen=self.MAX_LINES)
        self._told: dict[str, float] = {}  # беда -> когда о ней писали
        Thread(target=self._work, name='telegram', daemon=True).start()

    def emit(self, record: logging.LogRecord) -> None:
        is_trouble = record.levelno >= logging.WARNING
        if not self.settings or not (is_trouble or getattr(record, 'is_important', False)):
            return
        text = record.getMessage()
        if is_trouble and self._is_told(f'{record.name}: {text}', record.created):
            return
        moment = datetime.fromtimestamp(record.created).strftime('%H:%M')
        self._lines.append(f'{moment} {"❗ " if is_trouble else ""}{text}'[:self.MAX_LINE])

    def _is_told(self, trouble: str, now: float) -> bool:
        """Писали ли об этом недавно. Если нет, запоминает, что написали сейчас."""
        self._told = {known: at for known, at in self._told.items() if now - at < self.REPEAT_PAUSE}
        if trouble in self._told:
            return True
        self._told[trouble] = now
        return False

    def _work(self) -> None:
        while True:
            time.sleep(self.PERIOD)
            try:
                self._flush()
            except Exception:  # не отправилось и ладно: весь лог есть в кабинете, торговле это мешать не должно
                pass

    def _flush(self) -> None:
        text = ''
        while self._lines and len(text) + len(self._lines[0]) < self.MAX_MESSAGE:
            text += self._lines.popleft() + '\n'
        if text and self.settings:
            send(self.settings, text)
