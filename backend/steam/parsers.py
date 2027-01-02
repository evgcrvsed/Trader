"""Разбор ответов Steam в обычные структуры."""

from __future__ import annotations

import copy
import html
import json
import re
from typing import TYPE_CHECKING

from bs4 import BeautifulSoup

from steam.schemas import CardDrops, Offer

if TYPE_CHECKING:
    from steam.models import Game


def get_wallet_info_from_html(page: str) -> dict | None:
    match = re.search(r'var g_rgWalletInfo = (.*?);', page)
    return json.loads(match.group(1)) if match else None


def get_persona(page: str) -> tuple[str, str]:
    """Ник и аватар вошедшего из шапки страницы."""
    match = re.search(r'class="user_avatar[^>]*>\s*<img src="([^"]+)" alt="([^"]*)"', page)
    return (html.unescape(match[2]), match[1].replace('.jpg', '_full.jpg')) if match else ('', '')


def get_steam_id(page: str) -> str | None:
    """Чей это вход. None — страницу показали гостю."""
    match = re.search(r'g_steamID = "(\d+)"', page)
    return match.group(1) if match else None


def get_offers(rows: str) -> list[Offer]:
    """Строки поиска по магазину. У набора игр в одной строке номера всех его игр."""
    offers = []
    for row in BeautifulSoup(rows, 'html.parser').select('a.search_result_row'):
        address = re.search(r'/((?:app|sub|bundle)/\d+)', row['href'])
        price, picture = row.select_one('[data-price-final]'), row.select_one('img')
        if not address or not price or not row.get('data-ds-appid'):
            continue
        discount = row.select_one('[data-discount]')
        offers.append(Offer(
            id=address[1], name=row.select_one('.title').get_text(strip=True), image=picture['src'] if picture else '',
            price=int(price['data-price-final']), discount=int(discount['data-discount']) if discount else 0,
            app_ids=row['data-ds-appid'].split(','),
        ))
    return offers


def get_card_drops(html: str) -> tuple[list[CardDrops], int]:
    """Игры со страницы значков, где написано, сколько карточек ещё выпадет, и сколько всего таких страниц."""
    page = BeautifulSoup(html, 'html.parser')
    found = []
    for row in page.select('.badge_row'):
        if row.select_one('.salespend_card_drop_info'):  # праздничный набор: его карточки дают не за игру
            continue
        link, drops = row.select_one('a.badge_row_overlay'), row.select_one('.progress_info_bold')
        app = re.search(r'/gamecards/(\d+)/?$', link['href']) if link else None  # у набора из металлических карточек в конце ещё ?border=1
        if not app or not drops:
            continue
        left = re.search(r'(\d+) card drops? remaining', drops.get_text())
        hours = re.search(r'([\d,.]+) hrs', row.select_one('.badge_title_stats_playtime').get_text())
        name = row.select_one('.badge_title').find(string=True, recursive=False)
        found.append(CardDrops(
            app_id=app[1], name=' '.join(name.split()), drops_left=int(left[1]) if left else 0,
            hours=float(hours[1].replace(',', '')) if hours else 0,
        ))
    pages = [int(link.get_text()) for link in page.select('.pagelink') if link.get_text().isdigit()]
    return found, max(pages, default=1)


def get_package_apps(data: bytes) -> list[str]:
    """Какие игры внутри покупки. Steam описывает её в своём двоичном виде: вид значения, имя, само значение."""
    sizes = {2: 4, 3: 4, 4: 4, 6: 4, 7: 8, 10: 8}
    place, path, apps = 4, [], []  # первые четыре байта — номер вида записи
    while place < len(data):
        kind, place = data[place], place + 1
        if kind in (8, 11):  # конец вложенного списка
            if not path:
                break
            path.pop()
            continue
        end = data.index(0, place)
        name, place = data[place:end].decode(errors='replace'), end + 1
        if kind == 0:
            path.append(name)
        elif kind == 1:
            place = data.index(0, place) + 1
        else:
            value, place = data[place:place + sizes[kind]], place + sizes[kind]
            if path and path[-1] == 'appids':
                apps.append(str(int.from_bytes(value, 'little')))
    return apps


def merge_items_with_descriptions_from_inventory(inventory_response: dict, game: Game) -> dict:
    inventory = inventory_response.get('assets', [])
    if not inventory:
        return {}
    descriptions = {get_description_key(description): description for description in inventory_response['descriptions']}
    described = [item for item in inventory if get_description_key(item) in descriptions]  # без описания предмет не продать
    return merge_items(described, descriptions, context_id=game.context_id)


def merge_items_with_descriptions_from_offers(offers_response: dict) -> dict:
    descriptions = {get_description_key(offer): offer for offer in offers_response['response'].get('descriptions', [])}
    received_offers = offers_response['response'].get('trade_offers_received', [])
    sent_offers = offers_response['response'].get('trade_offers_sent', [])
    offers_response['response']['trade_offers_received'] = [
        merge_items_with_descriptions_from_offer(offer, descriptions) for offer in received_offers
    ]
    offers_response['response']['trade_offers_sent'] = [
        merge_items_with_descriptions_from_offer(offer, descriptions) for offer in sent_offers
    ]
    return offers_response


def merge_items_with_descriptions_from_offer(offer: dict, descriptions: dict) -> dict:
    merged_items_to_give = merge_items(offer.get('items_to_give', []), descriptions)
    merged_items_to_receive = merge_items(offer.get('items_to_receive', []), descriptions)
    offer['items_to_give'] = merged_items_to_give
    offer['items_to_receive'] = merged_items_to_receive
    return offer


def merge_items(items: list[dict], descriptions: dict, **kwargs) -> dict:
    merged_items = {}

    for item in items:
        description_key = get_description_key(item)
        description = copy.copy(descriptions[description_key])
        item_id = item.get('id') or item['assetid']
        description['contextid'] = item.get('contextid') or kwargs['context_id']
        description['id'] = item_id
        description['amount'] = item['amount']
        merged_items[item_id] = description

    return merged_items


def get_description_key(item: dict) -> str:
    return f'{item["classid"]}_{item["instanceid"]}'
