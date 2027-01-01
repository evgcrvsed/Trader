"""Разбор ответов Steam в обычные структуры."""

from __future__ import annotations

import copy
import json
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from steam.models import Game


def get_wallet_info_from_html(html: str) -> dict | None:
    match = re.search(r'var g_rgWalletInfo = (.*?);', html)
    return json.loads(match.group(1)) if match else None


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
