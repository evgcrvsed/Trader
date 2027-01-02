"""Подключение, каким пользуется клиент Steam. Сайту нельзя сказать, что игра запущена, а здесь можно.

Номера сообщений и полей — из описаний протокола: https://github.com/SteamDatabase/Protobufs
"""

from __future__ import annotations

import gzip
import random
import ssl
import struct
import time
from base64 import b64encode
from collections.abc import Callable, Iterable
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from enum import IntEnum
from typing import NamedTuple, TypeVar

import requests
import websocket
from rsa import PublicKey, encrypt

from steam.exceptions import ApiException, InvalidCredentials, PlayingElsewhere, TooManyRequests
from steam.guard import generate_one_time_code
from steam.models import SteamUrl
from steam.parsers import get_package_apps
from steam.protobuf import Message, encode
from steam.session import USER_AGENT, ProxyAdapter, open_tunnel

PROTOCOL = 65580
PROTOBUF = 0x80000000  # отметка в номере сообщения: дальше protobuf
LINUX = -203
DEVICE = 'ASFExtended'  # под этим именем бот виден в списке устройств аккаунта
LOGIN_ID = 0x54524144  # у каждого подключения своё, иначе Steam сочтёт нас и клиент владельца одним и выкинет кого-то из двух
STEAM_CLIENT, DEVICE_CODE = 1, 3  # вид входа и вид кода Steam Guard
REFUND_TIME = timedelta(days=14)
TIMEOUT = 20
SETTLE = 5  # сразу после входа Steam присылает покупки и говорит, не играет ли владелец

SILENCE = 60  # на пульс Steam отвечает, поэтому такая тишина значит, что связи нет

OK, LOGGED_IN_ELSEWHERE = 1, 6
TOO_OFTEN = (84, 87)
TRY_AGAIN = (2, 3, 10, 16, 20, 48, 49, 50)  # дело в сервере, подойдёт другой
DEAD_TOKEN = (5, 15, 26, 27)  # неверный, нет доступа, отозван, истёк
BORROWED = 0x4000  # игра из семейной библиотеки, покупал её не владелец
NEW_ITEMS = 5  # вид уведомления

T = TypeVar('T')


class Kind(IntEnum):
    MULTI = 1
    SERVICE_ANSWER = 147
    HEARTBEAT = 703
    LOG_ON_ANSWER = 751
    LOGGED_OFF = 757
    LICENSES = 780
    GAMES_PLAYED = 5410
    LOG_ON = 5514
    ITEMS = 5576
    ASK_ITEMS = 5577
    NOTIFICATIONS = 5599
    PACKAGES = 8903
    PACKAGES_ANSWER = 8904
    PLAYING_STATE = 9600
    SERVICE_CALL = 9804
    HELLO = 9805


class License(NamedTuple):
    """Покупка в библиотеке. Игр в ней может быть несколько."""

    package_id: int
    bought_at: datetime
    payment: int
    flags: int
    token: int

    @property
    def can_be_refunded(self) -> bool:
        """Подарки Steam, ключи и доставшееся вместе с железом вернуть нельзя."""
        is_purchase = self.payment not in (0, 1, 16) and not self.payment & 1024 and not self.flags & BORROWED
        return is_purchase and self.bought_at > datetime.now(UTC) - REFUND_TIME


class SteamConnection:
    def __init__(
        self, login: str, password: str, steam_id: str, shared_secret: str, token: str | None,
        save_token: Callable[[str | None], None], proxy: str | None = None,
    ) -> None:
        self.login = login
        self.password = password
        self.steam_id = int(steam_id)
        self.shared_secret = shared_secret
        self.token = token
        self.save_token = save_token
        self.proxy = proxy
        self._http = requests.Session()
        self._http.headers['User-Agent'] = USER_AGENT
        if proxy:
            self._http.proxies = {'https': proxy}
            self._http.mount('https://', ProxyAdapter())
        self._reset()

    def _reset(self) -> None:
        self._socket: websocket.WebSocket | None = None
        self.is_busy = False  # владелец играет на другом устройстве
        self._session_id = 0
        self._pulse = self._next_pulse = self._heard_at = 0.0
        self._answers: dict[int, tuple[Message, bytes]] = {}
        self._log_on_answer: Message | None = None
        self._licenses: list[License] | None = None
        self._packages: dict[int, list[str]] = {}
        self._items_count = 0
        self._has_news = False

    # Вход и выход

    def open(self) -> None:
        """Подключается и входит. Пароль нужен только первый раз, дальше хватает сохранённого права на вход."""
        for _ in range(3):
            self._connect()
            is_new = self.token is None
            if is_new:
                self.token = self._log_in()
                self.save_token(self.token)
            code = self._log_on()
            if code == OK:
                self._send(Kind.ASK_ITEMS)
                self.listen(SETTLE)
                return
            self.close()
            if code in TOO_OFTEN:
                raise TooManyRequests('Steam просит входить реже')
            if code in DEAD_TOKEN and not is_new:
                self.token = None
                self.save_token(None)
            elif code not in TRY_AGAIN:
                raise ApiException('Steam не пустил по подключению клиента, код %s', code)
        raise ApiException('Серверы Steam сейчас не принимают')

    def close(self) -> None:
        """Просто закрываем: если попрощаться, Steam может забыть право на вход, и в следующий раз понадобится пароль."""
        if self._socket:
            with suppress(ApiException, OSError, websocket.WebSocketException):
                if self._pulse and not self.is_busy:
                    self.play([])
                self._socket.close()
        self._reset()

    def _connect(self) -> None:
        self._reset()
        servers = self._load_servers()
        for server in random.sample(servers, min(len(servers), 4)):
            with suppress(OSError, websocket.WebSocketException):
                self._socket = self._dial(server)
                self._send(Kind.HELLO, encode((1, PROTOCOL)))
                return
        raise ApiException('До серверов Steam не достучаться')

    def _dial(self, server: str) -> websocket.WebSocket:
        url = f'wss://{server}/cmsocket/'
        if not self.proxy:
            return websocket.create_connection(url, timeout=TIMEOUT)
        host, _, port = server.partition(':')
        tunnel = open_tunnel(self.proxy, host, int(port or 443), TIMEOUT)
        secure = ssl.create_default_context().wrap_socket(tunnel, server_hostname=host)
        return websocket.create_connection(url, timeout=TIMEOUT, socket=secure)

    def _load_servers(self) -> list[str]:
        """Адреса самых свободных серверов."""
        url = f'{SteamUrl.API_URL}/ISteamDirectory/GetCMListForConnect/v1/'
        answer = self._http.get(url, params={'cellid': 0, 'cmtype': 'websockets'}, timeout=TIMEOUT).json()
        servers = [row for row in answer['response']['serverlist'] if row['type'] == 'websockets' and row['realm'] == 'steamglobal']
        return [row['endpoint'] for row in sorted(servers, key=lambda row: float(row['wtd_load']))][:20]

    def _log_in(self) -> str:
        """Вход с паролем и кодом Steam Guard."""
        key = self._call('GetPasswordRSAPublicKey', encode((1, self.login)))
        public_key = PublicKey(int(key.get_text(1), 16), int(key.get_text(2), 16))
        password = b64encode(encrypt(self.password.encode(), public_key)).decode()
        device = encode((1, DEVICE), (2, STEAM_CLIENT), (3, LINUX))
        attempt = self._call('BeginAuthSessionViaCredentials', encode(
            (2, self.login), (3, password), (4, key.get_int(3)), (5, True), (7, True), (8, 'Client'), (9, device),
        ))
        client_id, request_id = attempt.get_int(1), attempt.get_bytes(2)
        code = generate_one_time_code(self.shared_secret)
        self._call('UpdateAuthSessionWithSteamGuardCode', encode(
            (1, client_id), (2, self.steam_id), (3, code), (4, DEVICE_CODE), fixed64=[2],
        ))
        for _ in range(4):
            if token := self._call('PollAuthSessionStatus', encode((1, client_id), (2, request_id))).get_text(3):
                return token
            self.listen(5)
        raise InvalidCredentials('Steam не подтвердил вход')

    def _log_on(self) -> int:
        """Представляется Steam и возвращает код его ответа."""
        self._send(Kind.LOG_ON, encode(
            (1, PROTOCOL), (6, 'english'), (7, LINUX & 0xFFFFFFFF), (8, True), (11, encode((1, LOGIN_ID), fixed32=[1])),
            (96, DEVICE), (102, True), (108, self.token),
        ))
        answer = self._wait_for(lambda: self._log_on_answer)
        code = answer.get_int(1, 2)
        if code == OK:
            self._pulse = answer.get_int(3) or answer.get_int(2) or 9
            self._next_pulse = time.monotonic() + self._pulse
        return code

    # Игры

    def play(self, app_ids: Iterable[str]) -> None:
        """Сообщает Steam, что запущены эти игры, вместо прежних. Пока владелец играет сам, звать нельзя: Steam нас отключит."""
        games = [(1, encode((2, int(app_id)), fixed64=[2])) for app_id in app_ids]
        self._send(Kind.GAMES_PLAYED, encode(*games, (2, LINUX & 0xFFFFFFFF)))

    def take_news(self) -> bool:
        """Появлялось ли с прошлого раза что-то новое в инвентаре."""
        has_news, self._has_news = self._has_news, False
        return has_news

    def get_refunds(self) -> dict[str, datetime]:
        """До какого времени можно вернуть игры, купленные за последние две недели."""
        recent = {row.package_id: row for row in self._wait_for(lambda: self._licenses) if row.can_be_refunded}
        if not recent:
            return {}
        asked = [(1, encode((1, row.package_id), (2, row.token or None))) for row in recent.values()]
        self._send(Kind.PACKAGES, encode(*asked), random.getrandbits(62))
        self._wait_for(lambda: recent.keys() <= self._packages.keys() or None)

        refunds: dict[str, datetime] = {}
        for row in recent.values():
            for app_id in self._packages[row.package_id]:
                until = row.bought_at + REFUND_TIME
                refunds[app_id] = max(until, refunds.get(app_id, until))
        return refunds

    # Разговор со Steam

    def listen(self, seconds: float) -> None:
        """Столько времени отвечает Steam и запоминает, что он прислал."""
        until = time.monotonic() + seconds
        while (left := until - time.monotonic()) > 0:
            self._receive(left)

    def _wait_for(self, find: Callable[[], T | None]) -> T:
        until = time.monotonic() + TIMEOUT
        while (found := find()) is None:
            if (left := until - time.monotonic()) <= 0:
                raise ApiException('Steam не отвечает по подключению клиента')
            self._receive(left)
        return found

    def _call(self, method: str, body: bytes) -> Message:
        """Запрос, на который Steam отвечает отдельно: вход с паролем идёт через них."""
        job = random.getrandbits(62)
        self._send(Kind.SERVICE_CALL, body, job, f'Authentication.{method}#1')
        header, answer = self._wait_for(lambda: self._answers.pop(job, None))
        code = header.get_int(13, 2)
        if code == TOO_OFTEN:
            raise TooManyRequests('Steam просит входить реже')
        if code != OK:
            raise InvalidCredentials('Steam не принял вход, код %s', code)
        return Message(answer)

    def _send(self, kind: Kind, body: bytes = b'', job: int | None = None, method: str | None = None) -> None:
        is_signed = kind not in (Kind.HELLO, Kind.SERVICE_CALL)  # остальное — уже от имени аккаунта
        header = encode(
            (1, self.steam_id if is_signed else 0), (2, self._session_id if is_signed else 0), (10, job), (12, method),
            (32, 1 if method else None), fixed64=[1, 10],
        )
        try:
            self._socket.send_binary(struct.pack('<II', kind | PROTOBUF, len(header)) + header + body)
        except (OSError, websocket.WebSocketException) as error:
            raise ApiException('Связь со Steam оборвалась') from error

    def _receive(self, seconds: float) -> None:
        """Ждёт одно сообщение, но не дольше seconds. По пути шлёт пульс, без него Steam отключает."""
        now = time.monotonic()
        if self._pulse and now >= self._next_pulse:
            if now > self._heard_at + SILENCE:
                raise ApiException('Steam замолчал, связь оборвалась')
            self._send(Kind.HEARTBEAT, encode((1, True)))
            self._next_pulse = now + self._pulse
        if self._pulse:
            seconds = min(seconds, self._next_pulse - now)
        self._socket.settimeout(max(seconds, 0.05))
        try:
            data = self._socket.recv()
        except websocket.WebSocketTimeoutException:
            return
        except (OSError, websocket.WebSocketException) as error:
            raise ApiException('Связь со Steam оборвалась') from error
        self._heard_at = time.monotonic()
        if isinstance(data, bytes) and data:
            self._handle(data)

    def _handle(self, data: bytes) -> None:
        kind, size = struct.unpack_from('<II', data)
        header, body = Message(data[8:8 + size]) if kind & PROTOBUF else None, data[8 + size:]
        kind &= ~PROTOBUF
        if header is None:
            if kind in (Kind.LOG_ON_ANSWER, Kind.LOGGED_OFF):  # так отвечает сервер, которому сейчас плохо
                raise ApiException('Сервер Steam сейчас не принимает')
            return
        if kind == Kind.MULTI:
            self._unpack(Message(body))
        elif kind == Kind.SERVICE_ANSWER:
            self._answers[header.get_int(11)] = header, body
        elif kind == Kind.LOG_ON_ANSWER:
            self._session_id = header.get_int(2)
            self._log_on_answer = Message(body)
        elif kind == Kind.LICENSES:
            self._licenses = [
                License(row.get_int(1), datetime.fromtimestamp(row.get_int(2), UTC), row.get_int(6), row.get_int(7), row.get_int(17))
                for row in Message(body).get_all(2)
            ]
        elif kind == Kind.PLAYING_STATE:
            self.is_busy = bool(Message(body).get_int(2))
        elif kind == Kind.PACKAGES_ANSWER:
            answer = Message(body)
            self._packages |= {row.get_int(1): get_package_apps(row.get_bytes(5)) for row in answer.get_all(3)}
            self._packages |= dict.fromkeys(answer.get_ints(4), [])  # таких Steam не знает
        elif kind == Kind.ITEMS:
            self._count_items(Message(body).get_int(1))
        elif kind == Kind.NOTIFICATIONS:
            for row in Message(body).get_all(1):
                if row.get_int(1) == NEW_ITEMS:
                    self._count_items(row.get_int(2))
        elif kind == Kind.LOGGED_OFF:
            code = Message(body).get_int(1, 2)
            if code == LOGGED_IN_ELSEWHERE:
                raise PlayingElsewhere('Игра запущена на другом устройстве')
            raise ApiException('Steam завершил подключение, код %s', code)

    def _count_items(self, count: int) -> None:
        """Steam называет, сколько новых предметов владелец ещё не видел. Выпала карточка — число выросло."""
        self._has_news = self._has_news or count > self._items_count
        self._items_count = count

    def _unpack(self, multi: Message) -> None:
        """Несколько сообщений в одном, иногда сжатых."""
        data = multi.get_bytes(2)
        if multi.get_int(1):
            data = gzip.decompress(data)
        while data:
            size = int.from_bytes(data[:4], 'little')
            self._handle(data[4:4 + size])
            data = data[4 + size:]
