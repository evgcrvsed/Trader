import logging
from logging.handlers import RotatingFileHandler

from core.config import DATA_DIR

LEVEL_MARKS = {logging.WARNING: 'ВНИМАНИЕ: ', logging.ERROR: 'ОШИБКА: ', logging.CRITICAL: 'ОШИБКА: '}


class ShortFormatter(logging.Formatter):
    """31.12 20:41:05 | Снайпер  | текст. Уровень виден только у предупреждений и ошибок."""

    def __init__(self) -> None:
        super().__init__('%(asctime)s | %(name)-8s | %(mark)s%(message)s', '%d.%m %H:%M:%S')

    def format(self, record: logging.LogRecord) -> str:
        record.mark = LEVEL_MARKS.get(record.levelno, '')
        return super().format(record)


def setup_logging(level: str) -> None:
    DATA_DIR.mkdir(exist_ok=True)
    handlers = [
        logging.StreamHandler(),
        RotatingFileHandler(DATA_DIR / 'app.log', maxBytes=10_000_000, backupCount=5, encoding='utf-8'),
    ]
    for handler in handlers:
        handler.setFormatter(ShortFormatter())
    logging.basicConfig(level=level.upper(), handlers=handlers)
    logging.getLogger('urllib3').setLevel(logging.WARNING)  # на DEBUG печатает адреса с ключами Steam Guard
