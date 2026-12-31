"""Разбор страниц и ответов Steam в обычные структуры."""

from __future__ import annotations

import copy
import json
import re
from typing import TYPE_CHECKING

from bs4 import BeautifulSoup, Tag

from steam.exceptions import ApiException
from steam.utils import parse_rub, text_between

if TYPE_CHECKING:
    from steam.models import Game


def get_wallet_info_from_html(html: str) -> dict | None:
    match = re.search(r'var g_rgWalletInfo = (.*?);', html)
    return json.loads(match.group(1)) if match else None


def get_assets_from_html(html: str) -> dict:
    return json.loads(text_between(html, 'var g_rgAssets = ', ';\n'))


def get_shown_and_total_listings(html: str) -> tuple[int, int] | None:
    """Сколько лотов показано на странице и сколько всего. None — счётчика нет, лоты показаны все."""
    if '<span id="tabContentsMyActiveMarketListings_end">' not in html:
        return None
    shown = int(text_between(html, '<span id="tabContentsMyActiveMarketListings_end">', '</span>'))
    total = text_between(html, '<span id="tabContentsMyActiveMarketListings_total">', '</span>')
    return shown, int(total.replace(',', ''))


def get_multibuy_price_from_html(html: str) -> int:
    price_input = BeautifulSoup(html, 'html.parser').find('input', class_='market_dialog_input market_multi_price')
    if price_input is None:
        raise ApiException('на странице нет цены')
    return parse_rub(price_input.get('value'))


def get_links_from_search(payload: dict | None) -> list[str]:
    html = (payload or {}).get('results_html') or ''
    links = BeautifulSoup(html, 'html.parser').find_all('a', class_='market_listing_row_link')
    return [link.get('href') for link in links]


def get_orderbook_from_route_data(text: str) -> dict | None:
    """Стакан заявок со страницы лота.

    Steam перевёл страницу на SSR и выпилил из HTML Market_LoadOrderSpread,
    поэтому item_nameid оттуда больше не достать. Но та же страница с
    заголовком routeData отдаёт NDJSON с кэшем React Query, где стакан лежит
    под ключом ['market', 'orderbook', appid, market_hash_name] —
    то есть по имени предмета, без всякого item_nameid.

    Цены приходят целыми числами в копейках, парсить ' руб.' не надо.
    """
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            chunk = json.loads(line)
        except ValueError:
            continue

        if not isinstance(chunk, dict) or 'queryData' not in chunk:
            continue

        for query in json.loads(chunk['queryData']).get('queries', []):
            if query.get('queryKey', [])[:2] == ['market', 'orderbook']:
                return query['state']['data']

    return None


def merge_items_with_descriptions_from_inventory(inventory_response: dict, game: Game) -> dict:
    inventory = inventory_response.get('assets', [])
    if not inventory:
        return {}
    descriptions = {get_description_key(description): description for description in inventory_response['descriptions']}
    return merge_items(inventory, descriptions, context_id=game.context_id)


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


def merge_items_with_descriptions_from_listing(listings: dict, ids_to_assets_address: dict, descriptions: dict) -> dict:
    for listing_id, listing in listings.get('sell_listings').items():
        asset_address = ids_to_assets_address[listing_id]
        description = descriptions[asset_address[0]][asset_address[1]][asset_address[2]]
        listing['description'] = description
    return listings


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


def get_market_listings_from_html(html: str) -> dict:
    document = BeautifulSoup(html, 'html.parser')
    nodes = document.select('div[id=myListings]')[0].find_all('div', {'class': 'market_home_listing_table'})
    sell_listings_dict = {}
    buy_orders_dict = {}

    for node in nodes:
        if 'My sell listings' in node.text:
            sell_listings_dict = get_sell_listings_from_node(node)
        elif 'My listings awaiting confirmation' in node.text:
            sell_listings_awaiting_conf = get_sell_listings_from_node(node)
            for listing in sell_listings_awaiting_conf.values():
                listing['need_confirmation'] = True
            sell_listings_dict.update(sell_listings_awaiting_conf)
        elif 'My buy orders' in node.text:
            buy_orders_dict = get_buy_orders_from_node(node)

    return {'buy_orders': buy_orders_dict, 'sell_listings': sell_listings_dict}


def get_sell_listings_from_node(node: Tag) -> dict:
    sell_listings_raw = node.find_all('div', {'id': re.compile(r'mylisting_\d+')})
    sell_listings_dict = {}

    for listing_raw in sell_listings_raw:
        spans = listing_raw.select('span[title]')
        listing = {
            'listing_id': listing_raw.attrs['id'].replace('mylisting_', ''),
            'buyer_pay': spans[0].text.strip(),
            'you_receive': spans[1].text.strip()[1:-1],
            'created_on': listing_raw.find_all('div', {'class': 'market_listing_listed_date'})[0].text.strip(),
            'need_confirmation': False,
        }
        sell_listings_dict[listing['listing_id']] = listing

    return sell_listings_dict


def get_market_sell_listings_from_api(html: str) -> dict:
    document = BeautifulSoup(html, 'html.parser')
    sell_listings_dict = get_sell_listings_from_node(document)
    return {'sell_listings': sell_listings_dict}


def get_buy_orders_from_node(node: Tag) -> dict:
    buy_orders_raw = node.find_all('div', {'id': re.compile('mybuyorder_\\d+')})
    buy_orders_dict = {}

    for order in buy_orders_raw:
        qnt_price_raw = order.select('span[class=market_listing_price]')[0].text.split('@')
        order = {
            'order_id': order.attrs['id'].replace('mybuyorder_', ''),
            'quantity': int(qnt_price_raw[0].strip()),
            'price': qnt_price_raw[1].strip(),
            'item_name': order.a.text,
            'icon_url': order.select('img[class=market_listing_item_img]')[0].attrs['src'].rsplit('/', 2)[-2],
            'game_name': order.select('span[class=market_listing_game_name]')[0].text,
        }
        buy_orders_dict[order['order_id']] = order

    return buy_orders_dict


def get_listing_id_to_assets_address_from_html(html: str) -> dict:
    listing_id_to_assets_address = {}
    regex = r"CreateItemHoverFromContainer\( [\w]+, 'mylisting_([\d]+)_[\w]+', ([\d]+), '([\d]+)', '([\d]+)', [\d]+ \);"

    for match in re.findall(regex, html):
        listing_id_to_assets_address[match[0]] = [str(match[1]), match[2], match[3]]

    return listing_id_to_assets_address


def get_description_key(item: dict) -> str:
    return f'{item["classid"]}_{item["instanceid"]}'
