from __future__ import annotations

import enum
import json
import time
from http import HTTPStatus
from typing import TYPE_CHECKING, NamedTuple

from bs4 import BeautifulSoup

from steam import guard
from steam.exceptions import ConfirmationExpected, InvalidCredentials, TooManyRequests
from steam.models import ConfirmationType

if TYPE_CHECKING:
    import requests

    from steam.session import SteamSession


class Confirmation(NamedTuple):
    data_confid: str
    nonce: str
    creator_id: str
    type: int | None
    headline: str = ''
    summary: str = ''


class Tag(enum.Enum):
    CONF = 'conf'
    DETAILS = 'details'
    ALLOW = 'allow'
    CANCEL = 'cancel'


class ConfirmationExecutor:
    """Мобильные подтверждения Steam Guard."""

    CONF_URL = 'https://steamcommunity.com/mobileconf'

    def __init__(self, session: SteamSession) -> None:
        self.session = session

    def get_all(self) -> list[Confirmation]:
        return self._get_confirmations()

    def answer(self, confirmation: Confirmation, accept: bool) -> bool:
        return bool(self._send_confirmation(confirmation, Tag.ALLOW if accept else Tag.CANCEL).get('success'))

    def confirm_lots(self, listing_ids: set[str]) -> set[str]:
        """Подтверждает только эти лоты и возвращает те, что подтвердились. Остальное в Steam Guard не трогает."""
        lots = [
            conf for conf in self._get_confirmations()
            if conf.type == ConfirmationType.MARKET_LISTING and conf.creator_id in listing_ids
        ]
        return {lot.creator_id for lot in lots} if lots and self._accept_all(lots) else set()

    def confirm_purchase(self, confirmation_id: str) -> bool:
        """Подтверждает только эту покупку."""
        purchases = [
            conf for conf in self._get_confirmations()
            if conf.type == ConfirmationType.PURCHASE and conf.creator_id == confirmation_id
        ]
        return bool(purchases) and self._accept_all(purchases)

    def confirm_sell_listing(self, asset_id: str) -> dict:
        confirmations = self._get_confirmations()
        confirmation = self._select_sell_listing_confirmation(confirmations, asset_id)
        return self._send_confirmation(confirmation)

    def confirm_buy_order(self, confirmation_id: str) -> dict:
        for confirmation in self._get_confirmations():
            if confirmation.creator_id == confirmation_id:
                self._send_confirmation(confirmation)
        return {'success': True, 'message': 'All pending confirmations have been accepted.'}

    def send_trade_allow_request(self, trade_offer_id: str) -> dict:
        confirmations = self._get_confirmations()
        confirmation = self._select_trade_offer_confirmation(confirmations, trade_offer_id)
        return self._send_confirmation(confirmation)

    def _send_confirmation(self, confirmation: Confirmation, tag: Tag = Tag.ALLOW) -> dict:
        params = self._create_confirmation_params(tag.value)
        params['op'] = (tag.value,)
        params['cid'] = confirmation.data_confid
        params['ck'] = confirmation.nonce
        headers = {'X-Requested-With': 'XMLHttpRequest'}
        return self.session.http.get(f'{self.CONF_URL}/ajaxop', params=params, headers=headers).json()

    def _accept_all(self, confirmations: list[Confirmation]) -> bool:
        """Одним запросом: по одному Steam принимает подряд штук пять, а дальше отказывает."""
        data = self._create_confirmation_params(Tag.CONF.value) | {
            'op': Tag.ALLOW.value,
            'cid[]': [confirmation.data_confid for confirmation in confirmations],
            'ck[]': [confirmation.nonce for confirmation in confirmations],
        }
        answer = self.session.http.post(f'{self.CONF_URL}/multiajaxop', data=data).json()
        return bool(answer and answer.get('success'))

    def _get_confirmations(self) -> list[Confirmation]:
        for _ in range(5):
            response = self._fetch_confirmations_page()
            if response.status_code == HTTPStatus.TOO_MANY_REQUESTS:
                raise TooManyRequests('Steam Guard просит не частить (429)')
            page = (response.json() if response.status_code == HTTPStatus.OK else None) or {}
            if page.get('needauth'):
                raise InvalidCredentials('Вход больше не действует')
            if 'conf' in page:
                return [
                    Confirmation(
                        conf['id'], conf['nonce'], str(conf['creator_id']), conf.get('type'),
                        conf.get('headline') or '', '\n'.join(conf.get('summary') or []),
                    )
                    for conf in page['conf']
                ]
            time.sleep(1)
        raise ConfirmationExpected('Steam не отдал список подтверждений')

    def _fetch_confirmations_page(self) -> requests.Response:
        params = self._create_confirmation_params(Tag.CONF.value)
        headers = {'X-Requested-With': 'com.valvesoftware.android.steam.community'}
        response = self.session.http.get(f'{self.CONF_URL}/getlist', params=params, headers=headers)
        if 'Steam Guard Mobile Authenticator is providing incorrect Steam Guard codes.' in response.text:
            raise InvalidCredentials('Invalid Steam Guard file')
        return response

    def _fetch_confirmation_details_page(self, confirmation: Confirmation) -> str:
        tag = f'details{confirmation.data_confid}'
        params = self._create_confirmation_params(tag)
        response = self.session.http.get(f'{self.CONF_URL}/details/{confirmation.data_confid}', params=params)
        return response.json()['html']

    def _create_confirmation_params(self, tag_string: str) -> dict:
        steam_id = self.session.guard['steamid']
        timestamp = int(time.time())
        confirmation_key = guard.generate_confirmation_key(
            self.session.guard['identity_secret'], tag_string, timestamp,
        )
        return {
            'p': guard.generate_device_id(steam_id),
            'a': steam_id,
            'k': confirmation_key,
            't': timestamp,
            'm': 'android',
            'tag': tag_string,
        }

    def _select_trade_offer_confirmation(self, confirmations: list[Confirmation], trade_offer_id: str) -> Confirmation:
        for confirmation in confirmations:
            confirmation_details_page = self._fetch_confirmation_details_page(confirmation)
            confirmation_id = self._get_confirmation_trade_offer_id(confirmation_details_page)
            if confirmation_id == trade_offer_id:
                return confirmation
        raise ConfirmationExpected(f'нет подтверждения для обмена {trade_offer_id}')

    def _select_sell_listing_confirmation(self, confirmations: list[Confirmation], asset_id: str) -> Confirmation:
        for confirmation in confirmations:
            confirmation_details_page = self._fetch_confirmation_details_page(confirmation)
            confirmation_id = self._get_confirmation_sell_listing_id(confirmation_details_page)
            if confirmation_id == asset_id:
                return confirmation
        raise ConfirmationExpected(f'нет подтверждения для лота с предметом {asset_id}')

    @staticmethod
    def _get_confirmation_sell_listing_id(confirmation_details_page: str) -> str:
        soup = BeautifulSoup(confirmation_details_page, 'html.parser')
        scr_raw = soup.select('script')[2].string.strip()
        scr_raw = scr_raw[scr_raw.index("'confiteminfo', ") + 16:]
        scr_raw = scr_raw[: scr_raw.index(', UserYou')].replace('\n', '')
        return json.loads(scr_raw)['id']

    @staticmethod
    def _get_confirmation_trade_offer_id(confirmation_details_page: str) -> str:
        soup = BeautifulSoup(confirmation_details_page, 'html.parser')
        trade_offer_id = soup.select('.tradeoffer')
        if len(trade_offer_id) != 0:
            full_offer_id = soup.select('.tradeoffer')[0]['id']
            return full_offer_id.split('_')[1]
        else:
            div = soup.select('div')
            if len(div) > 3:
                return soup.select('div')[3].text.replace('\r', '').replace('\n', '').replace('\t', '')
            else:
                return ''
