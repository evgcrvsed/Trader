import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from functools import partial
from itertools import islice

from bots.base import BaseBot
from core.telegram import IMPORTANT
from domain.flips import Flip
from domain.orders import should_move
from domain.pricing import format_rub
from schemas.order import OrderRead
from schemas.settings import BuyerSettings
from services.market_item import MarketItemService
from services.order import APP_ID, GRACE, OrderService
from services.price import PriceService
from services.settings import SettingsService
from steam.client import SteamClient
from steam.exceptions import ApiException, InvalidCredentials, OrderRefused
from steam.schemas import BuyOrderResult

STEP = 15  # дел за проход: это до трёх минут, дольше продавца не задерживаем
IDLE_PAUSE = 5 * 60
RETRY_PAUSE = 30 * 60
REFUSED_PAUSE = 3 * 60 * 60
SYNC_EVERY = timedelta(days=1)
FAIL_PAUSE = timedelta(hours=1)
GONE_PAUSE = timedelta(days=1)  # за это время покупка точно появится в сделках
# Где мы первые, перебить могут в любой день. Остальные заявки держатся на обычной цене, а она меняется медленно
FIRST_LIFETIME = timedelta(days=1)
LIFETIME = timedelta(days=7)
FORGOTTEN = timedelta(days=30)  # предметы вне плана перечитываем раз в месяц: вдруг их снова стали покупать
CONFIRM_ATTEMPTS = 3
BIG_NEWS = 50  # о мелких перестановках в Telegram не пишем


class BuyerBot(BaseBot):
    """Держит заявки на скины TF2 намного дешевле их обычной цены. Купленное выставит продавец."""

    name = 'Закупка'

    def __init__(
        self, steam: SteamClient, prices: PriceService, items: MarketItemService, orders: OrderService, settings: SettingsService,
    ) -> None:
        super().__init__(steam)
        self.prices = prices
        self.items = items
        self.orders = orders
        self.settings = settings
        self.resume_at = 0.0
        self.synced_at = self.next_sync = datetime.min.replace(tzinfo=UTC)
        self.skipped: dict[str, datetime] = {}  # предмет -> до какого времени его не трогаем
        self.is_proven = False  # видели в Steam нашу заявку с правильной ценой
        self.trial: str | None = None  # предмет, на котором это проверяем
        self.was_on = False  # была ли закупка включена в прошлый проход
        self.is_stopping = False  # закупку выключили, снимаем заявки
        self.is_swept = False  # сняли все, и Steam это подтвердил
        self.balance = 0
        self.limit: int | None = None  # на какую сумму можно поставить нам. Узнаём, когда Steam откажет
        self.placed = 0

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
        elif not self.is_stopping:
            self.skipped.clear()  # только что выключили: снимаем всё, прежние паузы уже не важны
        if not is_on and not standing or self._is_sync_needed(standing):  # выключили: убеждаемся, что в Steam ничего не осталось
            self._sync()
            standing = self.orders.get_standing()

        settings, limit = self._get_settings(), self.limit
        paused = {name for name, until in self.skipped.items() if until > datetime.now(UTC)}
        plan = self.orders.get_plan(settings, self.balance, limit, paused) if settings.is_on else []
        done = 0
        can_move = self.orders.get_unsold_money() < settings.max_unsold
        for name, task in islice(self._get_tasks(plan, standing, paused, can_move), STEP):
            done += 1
            self.skipped[name] = datetime.now(UTC) + FAIL_PAUSE
            with self.patience.attempt(name):
                if task():
                    del self.skipped[name]
            if settings.is_on and not self.is_proven and self.orders.get_standing():
                self._prove()
            if self.limit != limit:
                break  # план теперь другой: невыгодное уступит место выгодному
        if not settings.is_on and not standing:
            self.is_swept, self.is_proven = True, False  # включат снова — первую заявку опять проверим
            if self.is_stopping:
                self.log.info('Закупка выключена, заявок в Steam не осталось', extra=IMPORTANT)
        else:
            self._report(done)
        self.is_stopping = not settings.is_on and bool(standing)
        self.resume_at = 0.0 if done else time.monotonic() + IDLE_PAUSE

    def _get_settings(self) -> BuyerSettings:
        """Читаем каждый раз заново, чтобы выключатель в кабинете действовал сразу."""
        return self.settings.get_trade().buyer

    def _get_tasks(
        self, plan: list[Flip], standing: list[OrderRead], paused: set[str], can_move: bool,
    ) -> Iterator[tuple[str, Callable[[], bool]]]:
        """Сначала снять лишнее, потом по плану от самого выгодного. Снятое ради новой цены поставит следующий проход."""
        flips = {flip.item.name: flip for flip in plan}
        orders = {order.name: order for order in standing}
        room = float('inf') if self.limit is None else self.limit - sum(order.price for order in standing)
        for name, order in orders.items():
            if not order.order_id or name in paused:
                continue
            flip = flips.get(name)
            # Переставляем, только если новую точно поставим: снять легко, а взамен Steam может не принять
            is_replaceable = can_move and flip is not None and flip.cost - order.price <= room
            if flip is None or is_replaceable and should_move(order.price, flip.cost, flip.item.buy_order):
                yield name, partial(self._cancel, order)

        for name, flip in flips.items():
            if name in paused:
                continue
            is_standing = name in orders
            lifetime = LIFETIME if is_standing and not flip.is_first else FIRST_LIFETIME
            # Цену мог недавно узнать и продавец, но без продаж она ничего не говорит о том, сколько предмет стоит на самом деле
            if min(flip.item.checked_at, flip.item.sold_checked_at) < datetime.now(UTC) - lifetime:
                yield name, partial(self._refresh, name, orders.get(name))
            elif not is_standing:
                yield name, partial(self._place, flip)

        for name in self.items.get_old(APP_ID, datetime.now(UTC) - FORGOTTEN, STEP) if plan else ():
            if name not in paused:
                yield name, partial(self._refresh, name)

    def _refresh(self, name: str, order: OrderRead | None = None) -> bool:
        book, history = self.steam.market.get_item(APP_ID, name)
        if order and order.price == book.buy_order:  # иначе заявка только дорожала бы: за своей же ценой не видно, что чужие ушли
            book = book.without_my_order(order.price)
        self.prices.save(APP_ID, name, book)
        self.items.save_history(APP_ID, name, history, book)
        return True

    # Сверка со Steam

    def _is_sync_needed(self, standing: list[OrderRead]) -> bool:
        return (
            self.next_sync <= datetime.now(UTC)
            or any(order.order_id is None and order.placed_at > self.synced_at for order in standing)  # ответ Steam потерялся
            or bool(standing and not self.is_proven)
            or any(trade.purchase.made_at > self.synced_at for trade in self.orders.get_purchases())
        )

    def _sync(self) -> None:
        """Заявку могли исполнить или снять без нас. Заодно проверяем, что Steam понимает наши цены так же, как мы."""
        now = datetime.now(UTC)
        wallet = self.steam.get_wallet_info()
        if wallet is None:
            raise InvalidCredentials('Вход больше не действует')
        if self.limit is not None:  # предел меняется вместе с балансом
            self.limit = self.limit * wallet.balance // self.balance if self.balance else None
        self.balance = wallet.balance
        found = {order.order_id: order for order in self.steam.market.get_my_orders()}
        gone, unseen = self.orders.match(list(found.values()))
        # Покупка появится в сделках не сразу, до этого второй раз не заказываем
        self.skipped |= dict.fromkeys(gone, now + GONE_PAUSE) | dict.fromkeys(unseen, now + GRACE)
        self.synced_at, self.next_sync = now, now + (GRACE if unseen else SYNC_EVERY)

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
            self.is_proven = True
        elif not self.is_proven and self.trial in gone:  # до самого дешёвого лота ей было далеко, значит, Steam мог понять цену иначе
            self._switch_off()
            self.log.error(
                '%s: первая заявка пропала раньше, чем я увидел её в Steam. Выключаю закупку. Посмотри в «Сделках», не купил ли её Steam дороже', self.trial,
            )

    def _switch_off(self) -> None:
        settings = self.settings.get_trade()
        settings.buyer.is_on = False
        self.settings.save_trade(settings)

    def _prove(self) -> None:
        """Самую первую заявку перечитываем: ошибись мы в цене, остальные обошлись бы дорого."""
        self._sync()
        if not self.is_proven:
            raise ApiException('Проверить первую заявку в Steam не вышло, остальные пока не ставлю')
        self.log.info('Первая заявка стоит в Steam с правильной ценой, ставлю остальные', extra=IMPORTANT)

    # Заявки

    def _place(self, flip: Flip) -> bool:
        name, price = flip.item.name, flip.cost
        id_ = self.orders.start(flip)
        result = self._request(name, price)
        if result.code == BuyOrderResult.OK and result.order_id:
            self.orders.accept(id_, result.order_id)
            self.placed += 1
            if not self.is_proven:
                self.trial = name
            return True

        if result.code == BuyOrderResult.LIMIT_EXCEEDED and result.limit is not None:
            self.orders.forget(id_)
            foreign = max(0, result.outstanding - self._get_total())  # заявки, которые поставил сам владелец
            known, self.limit = self.limit, result.limit - foreign
            return self.limit != known  # план теперь другой, и место для этой заявки может найтись
        if result.code in BuyOrderResult.ALREADY_ORDERED:
            self.orders.forget(id_)
            self.log.info('%s: на него уже стоит заявка, которую поставил не бот', name)
            return False
        # На непонятный ответ и сам сайт советует проверить, не появилась ли заявка. Поэтому запись оставляем: разберётся сверка
        reason = f'Steam не принял заявку на {name} за {format_rub(price)}, код {result.code}'
        if result.code in BuyOrderResult.ACCOUNT_TROUBLE:
            self.resume_at = time.monotonic() + REFUSED_PAUSE
            raise OrderRefused(reason)
        self.log.info(reason)
        raise ApiException(reason)

    def _request(self, name: str, price: int) -> BuyOrderResult:
        """Steam может попросить подтвердить заявку в Steam Guard и повторить запрос."""
        result = self.steam.market.create_order(APP_ID, name, price)
        for _ in range(CONFIRM_ATTEMPTS):
            if result.code != BuyOrderResult.NEEDS_CONFIRMATION or not result.confirmation_id:
                break
            self.steam.confirmations.confirm_purchase(result.confirmation_id)
            result = self.steam.market.create_order(APP_ID, name, price, result.confirmation_id)
        return result

    def _cancel(self, order: OrderRead) -> bool:
        """Новую ставим только после того, как Steam подтвердил снятие старой, иначе купим дважды."""
        try:
            self.steam.market.cancel_order(order.order_id)
        except ApiException:  # скорее всего, её только что исполнили: сверимся
            self.next_sync = datetime.now(UTC)
            raise
        self.orders.close(order.id)
        return True

    def _get_total(self) -> int:
        return sum(order.price for order in self.orders.get_standing())

    def _report(self, done: int) -> None:
        count = len(self.orders.get_standing())
        total = format_rub(self._get_total()) + (', больше Steam не разрешает' if self.limit is not None else '')
        if done:
            self.log.info('Заявок стоит: %d на %s', count, total)
        else:
            if self.placed >= BIG_NEWS:
                self.log.info('Расставил заявки: %d на %s', count, total, extra=IMPORTANT)
            self.placed = 0
