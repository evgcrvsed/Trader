"""Что можно узнать о предмете из ссылки на его лот."""

from urllib.parse import quote, unquote


def get_item_name(url: str) -> str:
    return unquote(url.rsplit('/', 1)[1])


def get_game_id(url: str) -> str:
    return url.split('/')[-2]


def make_url(game_id: str, name: str, listing_id: str | None = None) -> str:
    """Страница предмета, а с номером лота — сразу этот лот."""
    url = f'https://steamcommunity.com/market/listings/{game_id}/{quote(name, safe="")}'
    return f'{url}?detail={listing_id}' if listing_id else url
