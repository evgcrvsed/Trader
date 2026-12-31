"""Что можно узнать о предмете из ссылки на его лот."""

URL_ESCAPES = {
    '%20': ' ',
    '%28': '(',
    '%29': ')',
    '%3A': ':',
    '%27': "'",
    '%C3%9C': 'Ü',
    '%C3%B1': 'ñ',
    '%C3%B2': 'ò',
    '%2C': ', ',
}


def get_item_name(url: str) -> str:
    name = url.split('/')[-1]
    for escape, char in URL_ESCAPES.items():
        name = name.replace(escape, char)
    return name


def get_game_id(url: str) -> str:
    return url.split('/')[-2]
