"""Оплата корзины с баланса Steam. Шаги и поля те же, что у страницы оплаты на сайте."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Collection
from contextlib import suppress
from typing import TYPE_CHECKING, Any

from requests.exceptions import RequestException

from steam.exceptions import PurchaseRefused, PurchaseUnclear, TooManyRequests
from steam.models import COUNTRY, SteamUrl

if TYPE_CHECKING:
    from requests import Response

    from steam.session import SteamSession

URL = f'{SteamUrl.CHECKOUT_URL}/checkout'
PAID, WAITING = 1, 22  # ответы Steam: оплачено и «ещё проверяю»
STATUS_EVERY = 3  # секунд
STATUS_TRIES = 20
REASONS = {
    2: 'На балансе не хватает денег',
    8: 'В Steam уже есть незаконченная покупка, заверши её или отмени',
    9: 'Эта игра у тебя уже есть',
    13: 'Эту игру не продают в твоей стране',
    24: 'Сначала нужна другая игра, которой у тебя нет',
    44: 'Steam закрыл покупки на этом аккаунте, напиши в поддержку',
    45: 'В Steam уже есть незаконченная покупка, заверши её или отмени',
    46: 'Steam закрыл покупки на этом аккаунте, напиши в поддержку',
    52: 'В Steam уже есть незаконченная покупка, заверши её или отмени',
    53: 'Steam говорит, что покупок подряд слишком много, и просит подождать',
}
# Страница шлёт и пустые поля: адрес, карту и подарок. При оплате с баланса они не нужны
EMPTY_FIELDS = (
    'CardNumber', 'CardExpirationYear', 'CardExpirationMonth', 'FirstName', 'LastName', 'Address', 'AddressTwo', 'City', 'State',
    'PostalCode', 'Phone', 'ShippingFirstName', 'ShippingLastName', 'ShippingAddress', 'ShippingAddressTwo', 'ShippingCity',
    'ShippingState', 'ShippingPostalCode', 'ShippingPhone', 'GifteeEmail', 'GifteeName', 'GiftMessage', 'Sentiment', 'Signature',
    'BankAccount', 'BankCode', 'BankIBAN', 'BankBIC', 'TPBankID', 'BankAccountID', 'gidPaymentID',
)
BROWSER = {'language': 'ru', 'javaEnabled': 'false', 'colorDepth': 24, 'screenHeight': 1080, 'screenWidth': 1920}


class SteamCheckout:
    def __init__(self, session: SteamSession) -> None:
        self.http = session.http

    def pay(self, package_ids: Collection[int], price: int) -> None:
        """Платит с баланса за всю корзину. Если в ней лежит не то или стоит она не столько, не платит.

        PurchaseRefused — деньги не списаны. PurchaseUnclear — оплату отправили, а чем она кончилась, не известно.
        """
        self._open()
        transaction = self._start()
        try:
            self._check_receipt(transaction, package_ids, price)
        except (PurchaseRefused, RequestException, TooManyRequests):
            with suppress(PurchaseRefused, RequestException, TooManyRequests):  # брошенную оплату Steam забудет и сам
                self._post('canceltransaction', {'transid': transaction})
            raise
        self._finish(transaction)

    def _open(self) -> None:
        """Вход у страницы оплаты свой, его выдаёт та же страница, что продлевает вход на сайт."""
        response = self.http.get(f'{SteamUrl.LOGIN_URL}/jwt/refresh', params={'redir': f'{URL}/?accountcart=1'})
        if not response.ok or not response.url.startswith(URL) or 'g_bUseAccountCart = true' not in response.text:
            raise PurchaseRefused('Страница оплаты Steam не открылась')

    def _start(self) -> str:
        """Начинает оплату. Деньги на этом шаге ещё не списываются."""
        answer = self._post('inittransaction', dict.fromkeys(EMPTY_FIELDS, '') | {
            'gidShoppingCart': -1, 'gidReplayOfTransID': -1, 'bUseAccountCart': 1, 'PaymentMethod': 'steamaccount',
            'abortPendingTransactions': 0, 'bHasCardInfo': 0, 'Country': COUNTRY, 'ShippingCountry': COUNTRY,
            'bIsGift': 0, 'GifteeAccountID': 0, 'ScheduledSendOnDate': 0, 'bSaveBillingAddress': 0, 'bUseRemainingSteamAccount': 1,
            'bPreAuthOnly': 0,
        })
        self._check(answer)
        return answer['transid']

    def _check_receipt(self, transaction: str, package_ids: Collection[int], price: int) -> None:
        """Сверяет чек: те ли в нём игры, столько ли они стоят и хватит ли на них баланса."""
        params = {'count': 1, 'transid': transaction, 'purchasetype': 'self', 'microtxnid': -1, 'cart': -1, 'gidReplayOfTransID': -1}
        answer = self._read(self.http.get(f'{URL}/getfinalprice/', params=params))
        self._check(answer)
        if {line['packageid'] for line in answer['lineitems']} != set(package_ids):
            raise PurchaseRefused('В корзине Steam оказались другие игры')
        if int(answer['total']) != price:
            raise PurchaseRefused('Цена в Steam уже другая')
        if int(answer['steamAccountTotal']) != price:  # остальное Steam захотел бы взять с карты
            raise PurchaseRefused(REASONS[2])

    def _finish(self, transaction: str) -> None:
        """Тут списываются деньги. Что бы ни сломалось после этого запроса, считать покупку несостоявшейся нельзя."""
        try:
            answer = self._post('finalizetransaction', {'transid': transaction, 'CardCVV2': '', 'browserInfo': json.dumps(BROWSER)})
            for number in range(1, STATUS_TRIES + 1):
                if answer.get('success') != WAITING:
                    break
                time.sleep(STATUS_EVERY)
                answer = self._read(self.http.get(f'{URL}/transactionstatus/', params={'count': number, 'transid': transaction}))
        except Exception as error:
            raise PurchaseUnclear('Steam не ответил, прошла ли оплата') from error
        if answer.get('success') == PAID:
            return
        if reason := REASONS.get(answer.get('purchaseresultdetail')):
            raise PurchaseRefused(reason)
        raise PurchaseUnclear('Steam не сказал, прошла ли оплата')

    def _post(self, action: str, form: dict[str, Any]) -> dict[str, Any]:
        session_id = self.http.cookies.get_dict(domain=SteamUrl.CHECKOUT_URL.removeprefix('https://')).get('sessionid', '')
        headers = {'Origin': SteamUrl.CHECKOUT_URL, 'Referer': f'{URL}/?accountcart=1'}
        return self._read(self.http.post(f'{URL}/{action}/', data=form | {'sessionid': session_id}, headers=headers))

    @staticmethod
    def _read(response: Response) -> dict[str, Any]:
        try:
            answer = response.json() if response.ok else None
        except ValueError:
            answer = None
        if not isinstance(answer, dict):
            raise PurchaseRefused('Steam непонятно ответил на оплату: HTTP %s', response.status_code)
        return answer

    @staticmethod
    def _check(answer: dict[str, Any]) -> None:
        if answer.get('success') == PAID:
            return
        detail = answer.get('purchaseresultdetail')
        if reason := REASONS.get(detail) or re.sub(r'<[^>]+>', ' ', answer.get('specificerrortext') or '').strip():
            raise PurchaseRefused(reason)
        raise PurchaseRefused('Steam отказал в покупке, код %s', detail)
