from __future__ import annotations

import json
import time
import urllib.parse as urlparse
from typing import TYPE_CHECKING

from steam.exceptions import ApiException, SevenDaysHoldException
from steam.models import Asset, SteamUrl, TradeOfferState
from steam.parsers import (
    get_description_key,
    merge_items_with_descriptions_from_offer,
    merge_items_with_descriptions_from_offers,
)
from steam.utils import (
    account_id_to_steam_id,
    get_key_value_from_url,
    login_required,
    steam_id_to_account_id,
    text_between,
    texts_between,
)

if TYPE_CHECKING:
    from steam.confirmations import ConfirmationExecutor
    from steam.session import SteamSession


class SteamTrades:
    """Обмены. Торговый бот ими пока не пользуется."""

    def __init__(self, session: SteamSession, confirmations: ConfirmationExecutor) -> None:
        self.session = session
        self.confirmations = confirmations

    def get_trade_offers_summary(self) -> dict:
        params = {'key': self.session.api_key}
        return self.session.api_call('GET', 'IEconService', 'GetTradeOffersSummary', 'v1', params).json()

    def get_trade_offers(
        self,
        merge: bool = True,
        get_sent_offers: bool = True,
        get_received_offers: bool = True,
        use_webtoken: bool = False,
        max_retry: int = 5,
    ) -> dict:
        params = {
            'key' if not use_webtoken else 'access_token':
                self.session.api_key if not use_webtoken else self.session.access_token,
            'get_sent_offers': int(get_sent_offers),
            'get_received_offers': int(get_received_offers),
            'get_descriptions': 1,
            'language': 'english',
            'active_only': 1,
            'historical_only': 0,
            'time_historical_cutoff': '',
        }

        response = self._try_to_get_trade_offers(params, max_retry)
        if response is None:
            raise ApiException('Cannot get proper json from get_trade_offers method')
        response_with_active_offers = self._filter_non_active_offers(response)
        if merge:
            return merge_items_with_descriptions_from_offers(response_with_active_offers)
        else:
            return response_with_active_offers

    def _try_to_get_trade_offers(self, params: dict, max_retry: int) -> dict | None:
        response = None
        for _ in range(max_retry):
            try:
                response = self.session.api_call('GET', 'IEconService', 'GetTradeOffers', 'v1', params).json()
                break
            except json.decoder.JSONDecodeError:
                time.sleep(2)
                continue
        return response

    @staticmethod
    def _filter_non_active_offers(offers_response):
        offers_received = offers_response['response'].get('trade_offers_received', [])
        offers_sent = offers_response['response'].get('trade_offers_sent', [])

        offers_response['response']['trade_offers_received'] = list(
            filter(lambda offer: offer['trade_offer_state'] == TradeOfferState.Active, offers_received),
        )
        offers_response['response']['trade_offers_sent'] = list(
            filter(lambda offer: offer['trade_offer_state'] == TradeOfferState.Active, offers_sent),
        )

        return offers_response

    def get_trade_offer(self, trade_offer_id: str, merge: bool = True, use_webtoken: bool = False) -> dict:
        params = {'tradeofferid': trade_offer_id, 'language': 'english'}
        if use_webtoken:
            params['access_token'] = self.session.access_token
        else:
            params['key'] = self.session.api_key

        response = self.session.api_call('GET', 'IEconService', 'GetTradeOffer', 'v1', params).json()

        if merge and 'descriptions' in response['response']:
            descriptions = {get_description_key(offer): offer for offer in response['response']['descriptions']}
            offer = response['response']['offer']
            response['response']['offer'] = merge_items_with_descriptions_from_offer(offer, descriptions)

        return response

    def get_trade_history(
        self,
        max_trades: int = 100,
        start_after_time=None,
        start_after_tradeid=None,
        get_descriptions: bool = True,
        navigating_back: bool = True,
        include_failed: bool = True,
        include_total: bool = True,
    ) -> dict:
        params = {
            'key': self.session.api_key,
            'max_trades': max_trades,
            'start_after_time': start_after_time,
            'start_after_tradeid': start_after_tradeid,
            'get_descriptions': get_descriptions,
            'navigating_back': navigating_back,
            'include_failed': include_failed,
            'include_total': include_total,
        }
        return self.session.api_call('GET', 'IEconService', 'GetTradeHistory', 'v1', params).json()

    @login_required
    def get_trade_receipt(self, trade_id: str):
        html = self.session.http.get(f'https://steamcommunity.com/trade/{trade_id}/receipt').content.decode()
        return [json.loads(item) for item in texts_between(html, 'oItem = ', ';\r\n\toItem')]

    @login_required
    def accept_trade_offer(self, trade_offer_id: str) -> dict:
        trade = self.get_trade_offer(trade_offer_id, use_webtoken=True)
        trade_offer_state = TradeOfferState(trade['response']['offer']['trade_offer_state'])
        if trade_offer_state is not TradeOfferState.Active:
            raise ApiException(f'Invalid trade offer state: {trade_offer_state.name} ({trade_offer_state.value})')

        partner = self._fetch_trade_partner_id(trade_offer_id)
        accept_url = f'{SteamUrl.COMMUNITY_URL}/tradeoffer/{trade_offer_id}/accept'
        params = {
            'sessionid': self.session.session_id,
            'tradeofferid': trade_offer_id,
            'serverid': '1',
            'partner': partner,
            'captcha': '',
        }
        headers = {'Referer': self._get_trade_offer_url(trade_offer_id)}

        response = self.session.http.post(accept_url, data=params, headers=headers).json()
        if response.get('needs_mobile_confirmation', False):
            return self.confirmations.send_trade_allow_request(trade_offer_id)

        return response

    def _fetch_trade_partner_id(self, trade_offer_id: str) -> str:
        url = self._get_trade_offer_url(trade_offer_id)
        offer_response_text = self.session.http.get(url).text

        if 'You have logged in from a new device. In order to protect the items' in offer_response_text:
            raise SevenDaysHoldException("Account has logged in a new device and can't trade for 7 days")

        return text_between(offer_response_text, "var g_ulTradePartnerSteamID = '", "';")

    def decline_trade_offer(self, trade_offer_id: str) -> dict:
        url = f'https://steamcommunity.com/tradeoffer/{trade_offer_id}/decline'
        return self.session.http.post(url, data={'sessionid': self.session.session_id}).json()

    def cancel_trade_offer(self, trade_offer_id: str) -> dict:
        url = f'https://steamcommunity.com/tradeoffer/{trade_offer_id}/cancel'
        return self.session.http.post(url, data={'sessionid': self.session.session_id}).json()

    @login_required
    def make_offer(
        self, items_from_me: list[Asset], items_from_them: list[Asset], partner_steam_id: str, message: str = '',
    ) -> dict:
        offer = self._create_offer_dict(items_from_me, items_from_them)
        url = f'{SteamUrl.COMMUNITY_URL}/tradeoffer/new/send'
        params = {
            'sessionid': self.session.session_id,
            'serverid': 1,
            'partner': partner_steam_id,
            'tradeoffermessage': message,
            'json_tradeoffer': json.dumps(offer),
            'captcha': '',
            'trade_offer_create_params': '{}',
        }
        partner_account_id = steam_id_to_account_id(partner_steam_id)
        headers = {
            'Referer': f'{SteamUrl.COMMUNITY_URL}/tradeoffer/new/?partner={partner_account_id}',
            'Origin': SteamUrl.COMMUNITY_URL,
        }

        response = self.session.http.post(url, data=params, headers=headers).json()
        if response.get('needs_mobile_confirmation'):
            response.update(self.confirmations.send_trade_allow_request(response['tradeofferid']))

        return response

    @login_required
    def make_offer_with_url(
        self,
        items_from_me: list[Asset],
        items_from_them: list[Asset],
        trade_offer_url: str,
        message: str = '',
        case_sensitive: bool = True,
        confirm_trade: bool = True,
    ) -> dict:
        token = get_key_value_from_url(trade_offer_url, 'token', case_sensitive)
        partner_account_id = get_key_value_from_url(trade_offer_url, 'partner', case_sensitive)
        partner_steam_id = account_id_to_steam_id(partner_account_id)
        offer = self._create_offer_dict(items_from_me, items_from_them)
        url = f'{SteamUrl.COMMUNITY_URL}/tradeoffer/new/send'
        trade_offer_create_params = {'trade_offer_access_token': token}
        params = {
            'sessionid': self.session.session_id,
            'serverid': 1,
            'partner': partner_steam_id,
            'tradeoffermessage': message,
            'json_tradeoffer': json.dumps(offer),
            'captcha': '',
            'trade_offer_create_params': json.dumps(trade_offer_create_params),
        }
        headers = {
            'Referer': f'{SteamUrl.COMMUNITY_URL}{urlparse.urlparse(trade_offer_url).path}',
            'Origin': SteamUrl.COMMUNITY_URL,
        }

        response = self.session.http.post(url, data=params, headers=headers).json()
        if confirm_trade and response.get('needs_mobile_confirmation'):
            response.update(self.confirmations.send_trade_allow_request(response['tradeofferid']))

        return response

    @staticmethod
    def _create_offer_dict(items_from_me: list[Asset], items_from_them: list[Asset]) -> dict:
        return {
            'newversion': True,
            'version': 4,
            'me': {'assets': [asset.to_dict() for asset in items_from_me], 'currency': [], 'ready': False},
            'them': {'assets': [asset.to_dict() for asset in items_from_them], 'currency': [], 'ready': False},
        }

    @login_required
    def get_escrow_duration(self, trade_offer_url: str) -> int:
        headers = {
            'Referer': f'{SteamUrl.COMMUNITY_URL}{urlparse.urlparse(trade_offer_url).path}',
            'Origin': SteamUrl.COMMUNITY_URL,
        }
        response = self.session.http.get(trade_offer_url, headers=headers).text

        my_escrow_duration = int(text_between(response, 'var g_daysMyEscrow = ', ';'))
        their_escrow_duration = int(text_between(response, 'var g_daysTheirEscrow = ', ';'))

        return max(my_escrow_duration, their_escrow_duration)

    @staticmethod
    def _get_trade_offer_url(trade_offer_id: str) -> str:
        return f'{SteamUrl.COMMUNITY_URL}/tradeoffer/{trade_offer_id}'
