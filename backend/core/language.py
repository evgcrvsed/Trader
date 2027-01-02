"""Язык, на котором бот говорит с владельцем: в кабинете, в журнале и в Telegram.

Тексты в коде русские, перевод ищем по ним самим: tr('Steam ответил кодом %s', code). Чего нет в словаре, остаётся по-русски.
"""

from enum import StrEnum
from typing import Any

from core.english import ENGLISH


class Language(StrEnum):
    RU = 'ru'
    EN = 'en'


_current = Language.RU


def set_language(language: Language) -> None:
    global _current
    _current = language


def get_language() -> Language:
    return _current


def tr(text: str, *values: Any) -> str:
    """Значения тоже бывают фразами, например причина сбоя, поэтому ищем перевод и для них."""
    if _current is Language.EN:
        text = ENGLISH.get(text, text)
        values = tuple(ENGLISH.get(value, value) if isinstance(value, str) else value for value in values)
    return text % values if values else text


class TranslatedError(Exception):
    """Ошибка, о которой узнает владелец. Аргументы — фраза и значения для неё: переводим, только когда показываем."""

    def __str__(self) -> str:
        return tr(*self.args) if self.args else ''
