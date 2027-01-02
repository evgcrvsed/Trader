"""Названия предметов и ссылки на них."""

import re
from urllib.parse import quote, unquote

from steam.models import GameOptions


def get_item_name(url: str) -> str:
    return unquote(url.rsplit('/', 1)[1])


def get_title(app_id: str, name: str) -> str:
    """Как назвать предмет в кабинете. Гостю Steam переводит названия, а аккаунту нет, поэтому берём то, по которому предмет ищут.

    У вещей самого Steam впереди стоит номер игры: «357070-ULTAKAAR 03».
    """
    return re.sub(r'^\d+-| \(Trading Card\)$', '', name) if app_id == GameOptions.STEAM.app_id else name


def make_url(game_id: str, name: str, listing_id: str | None = None) -> str:
    """Страница предмета, а с номером лота — сразу этот лот."""
    url = f'https://steamcommunity.com/market/listings/{game_id}/{quote(name, safe="")}'
    return f'{url}?detail={listing_id}' if listing_id else url
