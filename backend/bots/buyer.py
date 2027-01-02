import math
import time
from collections.abc import Callable, Iterator
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from functools import partial
from itertools import chain, islice
from typing import ClassVar

from bots.base import STEAM_ERRORS, BaseBot
from core.control import StopRequested
from core.language import tr
from core.telegram import IMPORTANT
from domain.flips import Flip
from domain.orders import LIMIT_BALANCES, fit, is_too_expensive, should_move
from domain.pricing import format_rub
from schemas.market_item import ItemKey
from schemas.order import OrderRead
from schemas.settings import BuyerSettings
from services.market_item import MarketItemService
from services.order import GRACE, OrderService
from services.price import PriceService
from services.settings import SettingsService
from steam.client import SteamClient
from steam.exceptions import ApiException, InvalidCredentials, OrderRefused
from steam.schemas import BuyOrderResult

CHECKS_STEP = 15  # столько точных цен узнаём за проход, это минута
MOVES_STEP = 60  # и столько заявок за это же время ставим или переставляем
MOVES_PER_CHECK = 4
EXTRA_STEP = 300  # столько лишних заявок снимаем за проход: каждая занимает полсекунды
IDLE_PAUSE = 5 * 60
RETRY_PAUSE = 30 * 60
REFUSED_PAUSE = 3 * 60 * 60
SYNC_EVERY = timedelta(days=1)
FAIL_PAUSE = timedelta(hours=1)
GONE_PAUSE = timedelta(days=1)  # за это время покупка точно появится в сделках
FRESH = timedelta(hours=1)  # по данным старше этого заявку не ставим: цена могла измениться
SALES_LIFETIME = timedelta(days=2)
LIFETIME = timedelta(hours=6)  # стоящие перепроверяем и снимаем, если стало невыгодно. За полдня перебивают каждую третью
WATCHED_LIFETIME = timedelta(days=3)  # а если за ними присматривают через прокси, то реже: о переменах узнаем и так
WATCHED_PAUSE = timedelta(hours=3)  # не смотрели дольше — считаем, что не присматривают
HELP_PAUSE = timedelta(minutes=15)  # если прокси молчат дольше, цены для новых заявок аккаунт узнаёт сам
FORGOTTEN = timedelta(days=30)  # предметы вне плана перечитываем раз в месяц: вдруг их снова стали покупать
CONFIRM_ATTEMPTS = 3
BIG_NEWS = 50  # о мелких перестановках в Telegram не пишем
FULL_SHARE = 0.97  # занято столько от предела Steam — считаем, что занято всё
TELL_EVERY = 10 * 60.0  # и в журнал о них пишем не чаще

Task = tuple[ItemKey, Callable[[], bool]]  # о каком предмете дело и само дело


@dataclass
class Memory:
    """Что закупка знает о своих заявках. После смены настроек бот уже новый, а заявки в Steam прежние."""

    synced_at: datetime = datetime.min.replace(tzinfo=UTC)
    next_sync: datetime = datetime.min.replace(tzinfo=UTC)
    skipped: dict[ItemKey, datetime] = field(default_factory=dict)  # предмет -> до какого времени его не трогаем
    is_proven: bool = False  # видели в Steam нашу заявку с правильной ценой
    trial: tuple[ItemKey | None, str] = (None, '')  # предмет, на котором это проверяем, и номер заявки
    balance: int = 0
    limit: int | None = None  # на какую сумму можно поставить нам. Точно узнаём, когда Steam откажет
    seen: dict[ItemKey, datetime] = field(default_factory=dict)  # когда на предмет поглядывали через прокси
    doubts: set[ItemKey] = field(default_factory=set)  # где при этом что-то изменилось: там нужна точная цена
    wanted: list[ItemKey] = field(default_factory=list)  # что собираемся заказать, когда прокси узнают цену. Сначала самое выгодное
    watched_at: datetime = datetime.min.replace(tzinfo=UTC)  # когда прокси последний раз были готовы помочь


def is_fresh(flip: Flip, lifetime: timedelta) -> bool:
    """Продажи меняются медленнее цены, но совсем старым верить нельзя: без них не понять, сколько предмет стоит на самом деле."""
    item, now = flip.item, datetime.now(UTC)
    return not item.is_rough and item.checked_at >= now - lifetime and item.sold_checked_at >= now - max(lifetime, SALES_LIFETIME)


class BuyerBot(BaseBot):
    """Держит заявки намного дешевле обычной цены предметов. Купленное выставит продавец."""

    name = 'Закупка'
    _memories: ClassVar[dict[int, Memory]] = {}  # по аккаунтам

    def __init__(
        self, steam: SteamClient, prices: PriceService, items: MarketItemService, orders: OrderService, settings: SettingsService,
    ) -> None:
        super().__init__(steam)
        self.prices = prices
        self.items = items
        self.orders = orders
        self.settings = settings
        self.resume_at = 0.0
        self.memory = self.get_memory(orders.account_id)
        self.was_on = False  # была ли закупка включена в прошлый проход
        self.is_stopping = False  # закупку выключили, снимаем заявки
        self.is_swept = False  # сняли все, и Steam это подтвердил
        self.placed = 0
        self.told, self.told_at = 0, -TELL_EVERY  # что и когда последний раз писали в журнал

    @classmethod
    def get_memory(cls, account_id: int) -> Memory:
        return cls._memories.setdefault(account_id, Memory())

    @classmethod
    def forget(cls, account_id: int) -> None:
        """Торговлю запустили заново: пока она стояла, с заявками могло случиться что угодно."""
        cls._memories.pop(account_id, None)

    def has_work(self) -> bool:
        """Выключатель действует сразу, даже если бот отдыхает после сбоя."""
        return time.monotonic() >= self.resume_at or self.was_on and not self._get_settings().is_on

    def process(self) -> None:
        """Понемногу за раз: снимает лишние заявки, обновляет старые цены и ставит недостающие заявки."""
        self.resume_at = time.monotonic() + RETRY_PAUSE  # если сорвётся, пусть пока поработают другие
        self.was_on = is_on = self._get_settings().is_on
        standing = self.orders.get_standing()
        if is_on:
            self.is_swept = False
        elif self.is_swept or not self.orders.is_used():
            self.resume_at = time.monotonic() + IDLE_PAUSE
            return
        elif not self.is_stopping:  # только что выключили: снимаем всё, что стоит, даже если с ним не выходило
            for order in standing:
                self.memory.skipped.pop(order.key, None)
        if not is_on and not standing or self._is_sync_needed(standing):  # выключили: убеждаемся, что в Steam ничего не осталось
            try:
                self._sync()
            except STEAM_ERRORS:
                if is_on or not standing:
                    raise  # а снять то, о чём знаем, можно и без сверки
            standing = self.orders.get_standing()

        settings, limit = self._get_settings(), self.memory.limit
        paused = {key for key, until in self.memory.skipped.items() if until > datetime.now(UTC)}
        plan = self.orders.get_plan(settings, self.memory.balance, paused) if settings.is_on else []
        done = 0
        can_buy = self.orders.get_unsold_money() < settings.max_unsold
        self.memory.wanted = self._get_wanted(plan, standing, paused) if can_buy else []
        extra = islice(self._get_extra(plan, standing, paused), EXTRA_STEP)
        for key, task in chain(extra, self._get_tasks(plan, paused, can_buy)):
            done += 1
            self.memory.skipped[key] = datetime.now(UTC) + FAIL_PAUSE
            try:
                with self.patience.attempt(key.name):
                    if task():
                        del self.memory.skipped[key]
            except StopRequested:  # остановили мы сами, предмет ни при чём
                self.memory.skipped.pop(key, None)
                raise
            if settings.is_on and (self.memory.trial[1] or not self.memory.is_proven) and self.orders.get_standing():
                self._prove()
            if self.memory.limit != limit:
                break  # план теперь другой: невыгодное уступит место выгодному
        if not settings.is_on and not standing:
            self.is_swept, self.memory.is_proven = True, False  # включат снова — первую заявку опять проверим
            if self.is_stopping:
                self.log.info('Закупка выключена, заявок в Steam не осталось', extra=IMPORTANT)
        else:
            self._report(done)
        self.is_stopping = not settings.is_on and bool(standing)
        self.resume_at = 0.0 if done else time.monotonic() + IDLE_PAUSE

    def _get_settings(self) -> BuyerSettings:
        """Читаем каждый раз заново, чтобы выключатель в кабинете действовал сразу."""
        return self.settings.get_trade().buyer

    def _get_extra(self, plan: list[Flip], standing: list[OrderRead], paused: set[ItemKey]) -> Iterator[Task]:
        """Заявки, которые больше не нужны. Если цену знаем только примерно, сначала узнаём точно."""
        needed = {flip.item.key for flip in plan}
        rough = self.orders.get_rough(standing) if plan else set()  # закупку выключили — снимаем всё, и цены не нужны
        for order in standing:
            if not order.order_id or order.key in paused:
                continue
            if order.key in rough:
                yield order.key, partial(self._refresh, order.key, order)
            elif order.key not in needed:
                yield order.key, partial(self._cancel, order)

    def _choose(self, plan: list[Flip], standing: list[OrderRead]) -> set[ItemKey]:
        """На чём заявкам стоять: самое выгодное, что помещается в предел Steam."""
        return {flip.item.key for flip in fit(plan, self._get_limit(), {order.key: order.price for order in standing})}

    def _get_limit(self) -> int:
        """На какую сумму Steam разрешит заявки. Пока он ни разу не отказал, считаем сами."""
        return self.memory.balance * LIMIT_BALANCES if self.memory.limit is None else self.memory.limit

    def _get_wanted(self, plan: list[Flip], standing: list[OrderRead], paused: set[ItemKey]) -> list[ItemKey]:
        """Что заказать осталось, но цену пора узнать заново. Через прокси это минуты, а сам аккаунт спрашивал бы часами."""
        keys = self._choose(plan, standing) - {order.key for order in standing} - paused - self.memory.doubts
        return [flip.item.key for flip in plan if flip.item.key in keys and not is_fresh(flip, FRESH)]

    def _get_tasks(self, plan: list[Flip], paused: set[ItemKey], can_buy: bool) -> Iterator[Task]:
        """От самого выгодного к самому слабому. Цену Steam разрешает спрашивать редко, а ставить заявки часто.

        Поэтому, пока ждём своей очереди с ценой, успеваем поставить несколько заявок там, где она уже известна.
        """
        if not plan:
            return
        standing = self.orders.get_standing()  # перечитываем: лишние к этому времени уже сняли
        orders, wanted = {order.key: order for order in standing}, self._choose(plan, standing) if can_buy else set()
        open_plan = [
            (flip, orders.get(flip.item.key)) for flip in plan
            if flip.item.key not in paused and (flip.item.key in orders or flip.item.key in wanted)
        ]
        open_plan = [(flip, order) for flip, order in open_plan if order is None or order.order_id]
        checks = islice(self._get_checks(open_plan, paused), CHECKS_STEP)
        moves = islice(self._get_moves(open_plan, orders, wanted, can_buy), MOVES_STEP)
        is_busy = True
        while is_busy:
            is_busy = False
            for tasks, count in ((checks, 1), (moves, MOVES_PER_CHECK)):
                for task in islice(tasks, count):
                    is_busy = True
                    yield task

    def _get_checks(self, plan: list[tuple[Flip, OrderRead | None]], paused: set[ItemKey]) -> Iterator[Task]:
        """О чём нужно узнать точно. Цены для новых заявок обычно узнают прокси, аккаунту остаются спорные."""
        doubts = self.memory.doubts - paused
        is_helped = self.memory.watched_at > datetime.now(UTC) - HELP_PAUSE
        for flip, order in plan:
            key = flip.item.key
            is_known = key not in doubts and is_fresh(flip, self._get_lifetime(key) if order else FRESH)
            if is_known and (order is None or is_fresh(flip, FRESH) or not self._is_to_move(flip, order)):
                continue
            if order or key in doubts or not is_helped:
                yield key, partial(self._refresh, key, order)
        for key in doubts - {flip.item.key for flip, _ in plan}:  # первое место стоило слишком дорого, а теперь, похоже, нет
            yield key, partial(self._refresh, key)
        for app_id in {flip.item.app_id for flip, _ in plan}:
            for name in self.items.get_old(app_id, datetime.now(UTC) - FORGOTTEN, CHECKS_STEP):
                if (key := ItemKey(app_id, name)) not in paused:
                    yield key, partial(self._refresh, key)

    def _get_moves(
        self, plan: list[tuple[Flip, OrderRead | None]], orders: dict[ItemKey, OrderRead], wanted: set[ItemKey], can_buy: bool,
    ) -> Iterator[Task]:
        """Что можно сделать сразу: поставить новую заявку или перебить чужую. Лучшая находка занимает место самой слабой."""
        limit, doubts = self.memory.limit, self.memory.doubts.copy()
        room = math.inf if limit is None else limit - sum(order.price for order in orders.values())
        weakest = [order for flip, order in reversed(plan) if order and flip.item.key not in wanted] if can_buy else []
        for flip, order in plan:
            key = flip.item.key
            if key in doubts or not is_fresh(flip, FRESH):
                continue
            if order is None:
                while room < flip.cost and weakest:
                    weak = weakest.pop(0)
                    yield weak.key, partial(self._cancel, weak)
                    room += weak.price
                if room >= flip.cost:
                    yield key, partial(self._place, flip)
                    room -= flip.cost
                continue
            can_move = can_buy and room + order.price >= flip.cost  # снять легко, а взамен Steam может ничего не разрешить
            if is_too_expensive(order.price, flip) or can_move and self._is_to_move(flip, order):
                yield key, partial(self._cancel, order)
                if can_move and key not in self.memory.skipped:  # снялась, и покупки по ней не было
                    yield key, partial(self._place, flip)

    @staticmethod
    def _is_to_move(flip: Flip, order: OrderRead) -> bool:
        return is_too_expensive(order.price, flip) or should_move(order.price, flip.cost, flip.item.buy_order)

    def _get_lifetime(self, key: ItemKey) -> timedelta:
        """Сколько верить точной цене стоящей заявки."""
        seen_at = self.memory.seen.get(key)
        return WATCHED_LIFETIME if seen_at and seen_at > datetime.now(UTC) - WATCHED_PAUSE else LIFETIME

    def _refresh(self, key: ItemKey, order: OrderRead | None = None) -> bool:
        self.show('Проверяю, выгодно ли ещё покупать' if order else 'Узнаю свежую цену', item=key)
        self.memory.doubts.discard(key)
        page = self.steam.market.get_item(*key)
        book = page.book
        if order and order.price == book.buy_order:  # иначе заявка только дорожала бы: за своей же ценой не видно, что чужие ушли
            book = book.without_my_order(order.price)
        self.prices.save(*key, book)
        self.items.save_history(*key, page.history, book)
        self.orders.recognize(page.my_orders)
        is_shown = order is None or order.order_id in (None, *(mine.order_id for mine in page.my_orders))
        return is_shown or not self._close_gone(order)

    # Сверка со Steam

    def _is_sync_needed(self, standing: list[OrderRead]) -> bool:
        return (
            self.memory.next_sync <= datetime.now(UTC)
            or any(order.order_id is None and order.placed_at > self.memory.synced_at for order in standing)  # ответ Steam потерялся
            or bool(standing and not self.memory.is_proven)
            or any(trade.purchase.made_at > self.memory.synced_at for trade in self.orders.get_purchases())
        )

    def _sync(self) -> None:
        """Заявку могли исполнить или снять без нас. Заодно проверяем, что Steam понимает наши цены так же, как мы."""
        self.show('Сверяю свои заявки со Steam')
        now = datetime.now(UTC)
        before, self.memory.balance = self.memory.balance, self._load_balance()
        if self.memory.limit is not None:  # предел меняется вместе с балансом
            self.memory.limit = self.memory.limit * self.memory.balance // before if before else None
        rows, is_whole = self.steam.market.get_my_orders()
        found = {order.order_id: order for order in rows}
        gone, unseen = self.orders.match(rows, is_whole)
        # Покупка появится в сделках не сразу, до этого второй раз не заказываем
        self.memory.skipped |= dict.fromkeys(gone, now + GONE_PAUSE) | dict.fromkeys(unseen, now + GRACE)
        self.memory.synced_at, self.memory.next_sync = now, now + (GRACE if unseen else SYNC_EVERY)

        mine = {order.order_id: order for order in self.orders.get_standing() if order.order_id in found}
        wrong = [order for order in mine.values() if order.price != found[order.order_id].price]
        if wrong:
            self._switch_off()  # выключенная закупка снимет и остальные
            self.log.error(
                '%s: ставил заявку за %s, а в Steam она за %s. Снимаю все заявки и выключаю закупку',
                wrong[0].name, format_rub(wrong[0].price), format_rub(found[wrong[0].order_id].price),
            )
            for order in wrong:
                self._cancel(order)
        elif mine:
            self.memory.is_proven = True
        elif not self.memory.is_proven and self.memory.trial[0] in gone:  # до самого дешёвого лота ей было далеко, значит, Steam мог понять цену иначе
            self._switch_off()
            self.log.error(
                '%s: первая заявка пропала раньше, чем я увидел её в Steam. Выключаю закупку. Посмотри в «Сделках», не купил ли её Steam дороже',
                self.memory.trial[0].name,
            )
            with suppress(ApiException):  # вдруг она стоит, а список её не показал
                self.steam.market.cancel_order(self.memory.trial[1])

    def _load_balance(self) -> int:
        wallet = self.steam.get_wallet_info()
        if wallet is None:
            raise InvalidCredentials('Вход больше не действует')
        return wallet.balance

    def _switch_off(self) -> None:
        settings = self.settings.get_trade()
        settings.buyer.is_on = False
        self.settings.save_trade(settings)

    def _prove(self) -> None:
        """На самой первой заявке убеждаемся, что Steam понял цену так же, как мы, и что заявку можно снять. Потом ставим её снова."""
        self._sync()
        if not self.memory.is_proven:
            raise ApiException('Проверить первую заявку в Steam не вышло, остальные пока не ставлю')
        for order in self.orders.get_standing():
            try:
                if not self._cancel(order):  # её успели исполнить, и умеем ли мы снимать, ещё не известно
                    self.memory.is_proven = False
                    return
            except ApiException:
                self._switch_off()
                self.log.error('%s: первая заявка стоит, но снять её не вышло. Выключаю закупку, сними заявку на сайте', order.name)
                raise
        self.memory.trial = None, ''
        self.log.info('Первая заявка встала с правильной ценой и снялась, ставлю остальные', extra=IMPORTANT)

    # Заявки

    def _place(self, flip: Flip) -> bool:
        name, price = flip.item.name, flip.cost
        self.show('Ставлю заявку за %s', format_rub(price), item=flip.item.key)
        id_ = self.orders.start(flip)
        try:
            result = self._request(flip.item.key, price)
        except StopRequested:  # торговлю остановили, пока ждали своей очереди: до Steam заявка не дошла
            self.orders.forget(id_)
            raise
        if result.code == BuyOrderResult.OK and result.order_id:
            self.orders.accept(id_, result.order_id)
            self.placed += 1
            if not self.memory.is_proven:
                self.memory.trial = flip.item.key, result.order_id
            return True

        if result.code == BuyOrderResult.LIMIT_EXCEEDED and result.limit is not None:
            self.orders.forget(id_)
            foreign = max(0, result.outstanding - self._get_total())  # заявки, которые поставил сам владелец
            known, self.memory.limit, self.memory.balance = self.memory.limit, result.limit - foreign, self._load_balance()
            return self.memory.limit != known  # план теперь другой, и место для этой заявки может найтись
        if result.code in BuyOrderResult.ALREADY_ORDERED:
            self.orders.forget(id_)
            self.log.info('%s: на него уже стоит заявка, которую поставил не бот', name)
            return False
        # На непонятный ответ и сам сайт советует проверить, не появилась ли заявка. Поэтому запись оставляем: разберётся сверка
        reason = 'Steam не принял заявку на %s за %s, код %s', name, format_rub(price), result.code
        if result.code in BuyOrderResult.ACCOUNT_TROUBLE:
            self.resume_at = time.monotonic() + REFUSED_PAUSE
            raise OrderRefused(*reason)
        self.log.info(*reason)
        raise ApiException(*reason)

    def _request(self, key: ItemKey, price: int) -> BuyOrderResult:
        """Steam может попросить подтвердить заявку в Steam Guard и повторить запрос."""
        result = self.steam.market.create_order(*key, price)
        for _ in range(CONFIRM_ATTEMPTS):
            if result.code != BuyOrderResult.NEEDS_CONFIRMATION or not result.confirmation_id:
                break
            self.steam.confirmations.confirm_purchase(result.confirmation_id)
            result = self.steam.market.create_order(*key, price, result.confirmation_id)
        return result

    def _cancel(self, order: OrderRead) -> bool:
        """Новую ставим только после того, как Steam подтвердил снятие старой, иначе купим дважды."""
        self.show('Снимаю заявку за %s', format_rub(order.price), item=order.key)
        try:
            self.steam.market.cancel_order(order.order_id)
        except ApiException:  # скорее всего, её только что исполнили
            if self._close_gone(order):
                return False
            raise
        self.orders.close(order.id)
        return True

    def _close_gone(self, order: OrderRead) -> bool:
        """Спрашивает о заявке по номеру: в общем списке старых может и не быть. True — её больше нет."""
        if self.steam.market.is_order_standing(order.order_id):
            return False
        self.orders.close(order.id)
        self.memory.skipped[order.key] = datetime.now(UTC) + GONE_PAUSE
        return True

    def _get_total(self) -> int:
        return sum(order.price for order in self.orders.get_standing())

    def _report(self, done: int) -> None:
        count, money = len(self.orders.get_standing()), self._get_total()
        total = format_rub(money)
        if money >= self._get_limit() * FULL_SHARE:
            total = tr('%s, больше Steam не разрешает', total)
        if done:
            if abs(count - self.told) >= BIG_NEWS or time.monotonic() > self.told_at + TELL_EVERY:
                self.log.info('Заявок стоит: %d на %s', count, total)
                self.told, self.told_at = count, time.monotonic()
        else:
            if self.placed >= BIG_NEWS:
                self.log.info('Расставил заявки: %d на %s', count, total, extra=IMPORTANT)
            self.placed = 0
