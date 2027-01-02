"""Покупка игр с баланса Steam ради карточек."""

import logging
import threading
import time
from collections.abc import Collection
from contextlib import suppress
from datetime import UTC, datetime, timedelta

from requests.exceptions import RequestException

from db.session import get_db
from models import GamePurchase
from repositories.bargain import GamePurchaseRepository, OwnedGameRepository
from repositories.card_game import CardGameRepository
from schemas.bargain import GamePurchaseRead, OfferRead
from services.account import AccountService
from services.bargain import BargainService
from steam.client import SteamClient
from steam.exceptions import ApiException, PurchaseRefused, PurchaseUnclear, TooManyRequests
from steam.schemas import CartLine

WEEK = timedelta(days=7)
DOUBT_TIME = timedelta(days=1)  # за это время оплата либо проходит, либо Steam её отменяет
CARDS_TIME = timedelta(hours=2)  # за это время карточки купленной игры точно появятся на странице значков
OWNED_TRIES, OWNED_PAUSE = 3, 5  # игра появляется на аккаунте не сразу
CART_ERRORS = (ApiException, RequestException, TooManyRequests)

log = logging.getLogger('Steam')


class PurchaseService:
    """Покупает игры и помнит, что купил. Корзина у аккаунта одна, поэтому и покупка за раз тоже одна."""

    _lock = threading.Lock()

    def __init__(self, account_id: int) -> None:
        self.account_id = account_id
        self.bargains = BargainService(account_id)

    def get_all(self) -> list[GamePurchaseRead]:
        """Что купили, сначала свежее. Игра появилась на аккаунте — значит, оплата прошла, даже если Steam тогда промолчал."""
        owned = self.bargains.get_owned()
        with get_db() as session:
            bought = [GamePurchaseRead.model_validate(row) for row in GamePurchaseRepository(session, self.account_id).get_own()]
            with_cards = {game.app_id for game in CardGameRepository(session, self.account_id).get_own()}
        since = datetime.now(UTC) - CARDS_TIME
        return [
            row.model_copy(update={
                'is_paid': row.is_paid or not owned.isdisjoint(row.app_ids),
                'is_empty': row.bought_at < since and with_cards.isdisjoint(row.app_ids),
            }) for row in bought
        ]

    def forget(self, purchase_id: int) -> None:
        """Деньги за игру вернулись: её на аккаунте больше нет."""
        with get_db() as session:
            repo = GamePurchaseRepository(session, self.account_id)
            purchase = repo.get_by_id(purchase_id)
            if purchase and purchase.account_id == self.account_id:
                OwnedGameRepository(session, self.account_id).delete_ids(purchase.app_ids)
                repo.delete(purchase)

    def get_auto_spent(self) -> int:
        """Сколько бот потратил сам за последнюю неделю."""
        with get_db() as session:
            return GamePurchaseRepository(session, self.account_id).get_auto_spent(datetime.now(UTC) - WEEK)

    def get_allowance(self, week_limit: int) -> int:
        """Сколько бот может потратить сам прямо сейчас: за неделю не больше предела и не больше, чем лежит на балансе."""
        balance, left = AccountService().get(self.account_id).balance, week_limit - self.get_auto_spent()
        return left if balance is None else min(left, balance)

    def get_doubt(self) -> tuple[str, str] | None:
        """Почему сами сейчас не покупаем: фраза и название игры. None — препятствий нет."""
        for row in self.get_all():
            if row.is_empty and row.is_paid:
                return 'Из %s карточки не выпадают, поэтому игры больше не покупаю. Верни за неё деньги и убери её на вкладке «Куплено»', row.name
            if not row.is_paid and row.bought_at > datetime.now(UTC) - DOUBT_TIME:
                return 'Steam не сказал, прошла ли оплата за %s. Пока не ясно, игры не покупаю', row.name
        return None

    def buy(self, steam: SteamClient, offer: OfferRead, is_auto: bool) -> None:
        """Платит за одну игру или набор с баланса. PurchaseRefused — деньги на месте, PurchaseUnclear — не известно."""
        if not offer.package_id:
            raise PurchaseRefused('Эту игру отсюда не купить, открой её в магазине')
        with self._lock:
            owned = self.bargains.get_owned()
            news = [app_id for app_id in offer.app_ids if app_id not in owned]
            if not news:
                raise PurchaseRefused('Эта игра у тебя уже есть')
            before = steam.store.get_cart().lines
            if not all(line.is_simple for line in before):
                raise PurchaseRefused('В корзине Steam лежит подарок, набор или скрытая игра. Сначала оплати их или убери')
            try:
                self._leave_alone(steam, offer.package_id, before)
                self._pay(steam, offer, news, is_auto)
            except Exception as error:
                self._restore_cart(steam, before, None if isinstance(error, PurchaseRefused) else offer.package_id)
                raise
            self._restore_cart(steam, before, offer.package_id)

    def _pay(self, steam: SteamClient, offer: OfferRead, news: Collection[str], is_auto: bool) -> None:
        purchase_id = self._note(offer, news, is_auto)  # если дальше что-то оборвётся, запись о покупке останется
        try:
            steam.checkout.pay([offer.package_id], offer.price)
        except PurchaseUnclear:
            if not self._is_received(steam, news):
                raise
        except Exception:  # до списания денег дело не дошло
            self._cancel(purchase_id)
            raise
        with get_db() as session:
            GamePurchaseRepository(session, self.account_id).get_by_id(purchase_id).is_paid = True
        self.bargains.add_owned(news)

    @staticmethod
    def _is_received(steam: SteamClient, news: Collection[str]) -> bool:
        """Steam не сказал, прошла ли оплата, но если игра уже на аккаунте, то прошла."""
        for _ in range(OWNED_TRIES):
            time.sleep(OWNED_PAUSE)
            with suppress(*CART_ERRORS):
                if not steam.store.get_owned_games().isdisjoint(news):
                    return True
        return False

    def _note(self, offer: OfferRead, news: Collection[str], is_auto: bool) -> int:
        with get_db() as session:
            purchase = GamePurchase(
                account_id=self.account_id, offer_id=offer.id, name=offer.name, image=offer.image, app_ids=list(news),
                price=offer.price, bought_at=datetime.now(UTC), is_auto=is_auto, is_paid=False,
            )
            GamePurchaseRepository(session, self.account_id).add(purchase)
            session.flush()
            return purchase.id

    def _cancel(self, purchase_id: int) -> None:
        with get_db() as session:
            repo = GamePurchaseRepository(session, self.account_id)
            repo.delete(repo.get_by_id(purchase_id))

    # Steam берёт деньги сразу за всю корзину. Поэтому на время покупки в ней остаётся только наша игра

    @staticmethod
    def _leave_alone(steam: SteamClient, package_id: int, lines: list[CartLine]) -> None:
        """Оставляет в корзине одну эту игру."""
        for line in lines:
            if line.package_id != package_id:
                steam.store.remove_from_cart(line.id)
        if all(line.package_id != package_id for line in lines):
            steam.store.add_to_cart([package_id])

    @staticmethod
    def _restore_cart(steam: SteamClient, before: list[CartLine], bought: int | None) -> None:
        """Делает корзину такой, какой она была. bought — эту игру купили или, может быть, купили: второй раз она там не нужна."""
        wanted = {line.package_id for line in before} - {bought}
        try:
            cart = steam.store.get_cart()
            for line in cart.lines:
                if line.package_id not in wanted:
                    steam.store.remove_from_cart(line.id)
            if missing := wanted - cart.package_ids:
                steam.store.add_to_cart(missing)
        except CART_ERRORS:
            log.warning('Не вышло вернуть в корзину Steam то, что в ней лежало. Игр было: %d', len(wanted))
