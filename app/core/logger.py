import logging
from logging.handlers import RotatingFileHandler

from core.config import DATA_DIR
from core.telegram import TelegramHandler
from schemas.telegram import TelegramSettings

LOG_FILE = DATA_DIR / 'app.log'
LEVEL_MARKS = {logging.WARNING: 'ВНИМАНИЕ: ', logging.ERROR: 'ОШИБКА: ', logging.CRITICAL: 'ОШИБКА: '}


class ShortFormatter(logging.Formatter):
    """31.12 20:41:05 | Продавец | текст. Уровень виден только у предупреждений и ошибок."""

    def __init__(self) -> None:
        super().__init__('%(asctime)s | %(name)-8s | %(mark)s%(message)s', '%d.%m %H:%M:%S')

    def format(self, record: logging.LogRecord) -> str:
        record.mark = LEVEL_MARKS.get(record.levelno, '')
        return super().format(record)


telegram = TelegramHandler()


def setup_logging() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    handlers = [logging.StreamHandler(), RotatingFileHandler(LOG_FILE, maxBytes=10_000_000, backupCount=5, encoding='utf-8')]
    for handler in handlers:
        handler.setFormatter(ShortFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[*handlers, telegram])
    # На подробном уровне библиотеки печатают адреса с ключами Steam Guard и каждое обращение к кабинету
    for library in ('urllib3', 'uvicorn', 'asyncio', 'python_multipart', 'alembic'):
        logging.getLogger(library).setLevel(logging.WARNING)


def set_telegram(settings: TelegramSettings | None) -> None:
    """Дублировать лог в Telegram. None — не нужно."""
    telegram.settings = settings


def set_verbose(is_verbose: bool) -> None:
    logging.getLogger().setLevel(logging.DEBUG if is_verbose else logging.INFO)
