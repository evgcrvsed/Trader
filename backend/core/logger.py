import logging
from logging.handlers import RotatingFileHandler

from core.config import DATA_DIR
from core.language import tr
from core.telegram import TelegramHandler
from schemas.telegram import TelegramSettings

LOG_FILE = DATA_DIR / 'app.log'
LEVEL_MARKS = {'warning': 'ВНИМАНИЕ: ', 'error': 'ОШИБКА: '}


class TranslatedRecord(logging.LogRecord):
    """Запись на языке владельца. Строк библиотек в словаре нет, поэтому они остаются какими были."""

    def getMessage(self) -> str:
        if isinstance(self.args, tuple):  # словарь тоже бывает: log.info('%(name)s', {'name': ...})
            return tr(str(self.msg), *self.args)
        return super().getMessage()


class ShortFormatter(logging.Formatter):
    """31.12 20:41:05 | Продавец | текст. Уровень виден только у предупреждений и ошибок."""

    def __init__(self) -> None:
        super().__init__('%(asctime)s | %(source)-8s | %(mark)s%(message)s', '%d.%m %H:%M:%S')

    def format(self, record: logging.LogRecord) -> str:
        record.source = tr(record.name)
        record.mark = tr(LEVEL_MARKS.get(record.levelname.lower(), ''))
        return super().format(record)


def explain_crash(record: logging.LogRecord) -> bool:
    """О сбое в самом кабинете uvicorn пишет под своим именем и по-английски."""
    record.name = 'Кабинет'
    if str(record.msg).startswith('Exception in ASGI application'):
        record.msg, record.args = 'Внутренний сбой, подробности в журнале', ()
    return True


telegram = TelegramHandler()


def setup_logging() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    logging.setLogRecordFactory(TranslatedRecord)
    handlers = [logging.StreamHandler(), RotatingFileHandler(LOG_FILE, maxBytes=10_000_000, backupCount=5, encoding='utf-8')]
    for handler in handlers:
        handler.setFormatter(ShortFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[*handlers, telegram])
    # На подробном уровне библиотеки печатают адреса с ключами Steam Guard и каждое обращение к кабинету
    for library in ('urllib3', 'uvicorn', 'asyncio', 'alembic'):
        logging.getLogger(library).setLevel(logging.WARNING)
    logging.getLogger('uvicorn.error').addFilter(explain_crash)


def set_telegram(settings: TelegramSettings | None) -> None:
    """Дублировать лог в Telegram. None — не нужно."""
    telegram.settings = settings


def set_verbose(is_verbose: bool) -> None:
    logging.getLogger().setLevel(logging.DEBUG if is_verbose else logging.INFO)
