"""Примерные цены карточек всех игр одним файлом с сайта steam.tools. Точные потом узнаём у самого маркета."""

import requests
from pydantic import BaseModel

URL = 'https://cdn.steam.tools/data'
VERSION = 2
TIMEOUT = 30


class CardAverage(BaseModel):
    """Карточки одной игры в среднем."""

    name: str  # название игры
    size: int  # сколько карточек в наборе
    price: int  # сколько в среднем просят за одну, в копейках


class SteamToolsError(Exception):
    """Сайт не ответил или поменял файл."""


def get_card_averages(currency: str) -> dict[str, CardAverage]:
    """Номер игры -> её карточки в среднем. Цены там в центах, по самым дешёвым лотам, обновляются раз в день-полтора."""
    try:
        rate = _load('currency.json')[currency]
        sets = _load('set_data_v2.json')
        if sets['v'] != VERSION:
            raise SteamToolsError
        return {
            # Цены в центах округлены, и у дешёвых карточек это заметно, поэтому отнимаем полцента
            str(row[0]): CardAverage(name=row[1], size=row[2], price=max(0, round((row[11][1] / row[2] - 0.5) * rate)))
            for row in sets['rows'] if row[11] and row[2]
        }
    except (requests.RequestException, LookupError, TypeError, ValueError) as error:
        raise SteamToolsError from error


def _load(name: str) -> dict:
    response = requests.get(f'{URL}/{name}', timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()
