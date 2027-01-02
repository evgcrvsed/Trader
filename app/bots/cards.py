import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime

from core.telegram import IMPORTANT
from domain.cards import ASIDE_TIME, DRY_HOURS, NEVER_PLAY, READY_HOURS, can_play, choose_games
from schemas.card import CardGameRead
from schemas.settings import CardSettings
from services.card import CardService
from steam.client import SteamClient
from steam.connection import SteamConnection

CHECK_EVERY = 15 * 60  # раз в столько перечитываем остаток, даже если о новых предметах Steam ничего не сказал
TICK = 10  # за столько секунд замечаем, что выбивание выключили
AFTER_DROP = 30  # страница значков узнаёт о выпавшей карточке не сразу
AFTER_OWNER = 5 * 60  # владелец вышел из игры: вдруг он только перезапускает её


class CardFarmer:
    """Выбивает карточки: держит подключение к Steam и сообщает ему, что игра запущена."""

    name = 'Карточки'

    def __init__(
        self, steam: SteamClient, connection: SteamConnection, cards: CardService, get_settings: Callable[[], CardSettings],
    ) -> None:
        self.log = logging.getLogger(self.name)
        self.steam = steam
        self.connection = connection
        self.cards = cards
        self.get_settings = get_settings
        self.playing: list[CardGameRead] = []
        self.activity = ''
        self.refunds: dict[str, datetime] = {}
        self.hours: dict[str, float] = {}  # сколько наиграли сами: на странице значков часы появляются с опозданием
        self.dry: dict[str, float] = {}  # сколько часов игра не приносит карточек

    def process(self) -> None:
        """Выбивает всё, что можно. Возвращается, когда играть больше не во что или выбивание выключили."""
        if not any(can_play(game, keep_refunds=False) for game in self._look()):  # незачем и подключаться
            return
        try:
            self.connection.open()
            self.refunds = self.connection.get_refunds()
            while games := self._get_playable():
                if self.connection.is_busy:
                    self._wait_for_owner()
                else:
                    self._play(choose_games(games))
        finally:
            self.playing, self.activity = [], ''
            self.connection.close()

    def _look(self) -> list[CardGameRead]:
        """Перечитывает остаток карточек на странице значков."""
        found = [row for row in self.steam.community.get_card_drops() if row.app_id not in NEVER_PLAY]
        news = self.cards.save(found, self.refunds)
        games = self.cards.get_all()
        for app_id, count in news.items():
            self.dry.pop(app_id, None)
            self.log.info('%s: выпало карточек: %d', next(game.name for game in games if game.app_id == app_id), count)
        if news and not any(game.drops_left for game in games):
            self.log.info('Выбил все карточки', extra=IMPORTANT)
        for game in games:
            self.hours[game.app_id] = game.hours = max(game.hours, self.hours.get(game.app_id, 0))
        return games

    def _get_playable(self) -> list[CardGameRead]:
        settings = self.get_settings()
        if not settings.is_on:
            return []
        return [game for game in self._look() if can_play(game, settings.keep_refunds)]

    def _play(self, games: list[CardGameRead]) -> None:
        """Держит игры запущенными, пока не пора заново посмотреть, что осталось."""
        self._say(describe(games))
        if [game.app_id for game in games] != [game.app_id for game in self.playing]:  # повтор сбил бы Steam счёт времени
            self.connection.play([game.app_id for game in games])
        self.playing = games
        started_at = time.monotonic()
        while (left := started_at + CHECK_EVERY - time.monotonic()) > 0 and self.get_settings().is_on:
            self.connection.listen(min(TICK, left))
            if self.connection.is_busy:
                self.playing = []
                break
            if self.connection.take_news():
                self.connection.listen(AFTER_DROP)
                break
        self._count_hours(games, (time.monotonic() - started_at) / 3600)

    def _count_hours(self, games: list[CardGameRead], hours: float) -> None:
        for game in games:
            self.hours[game.app_id] += hours
        if len(games) > 1 or games[0].hours < READY_HOURS:
            return
        game = games[0]
        self.dry[game.app_id] = self.dry.get(game.app_id, 0) + hours
        if self.dry[game.app_id] >= DRY_HOURS and not self.connection.is_busy:
            self.cards.put_aside(game.app_id, datetime.now(UTC) + ASIDE_TIME)
            self.log.warning('%s: за %d часов не выпало ни одной карточки, откладываю на неделю', game.name, DRY_HOURS)

    def _wait_for_owner(self) -> None:
        self._say('Ты сейчас играешь сам, карточки подождут')
        free_at = time.monotonic() + AFTER_OWNER
        while time.monotonic() < free_at and self.get_settings().is_on:
            self.connection.listen(TICK)
            if self.connection.is_busy:
                free_at = time.monotonic() + AFTER_OWNER

    def _say(self, text: str) -> None:
        if text != self.activity:
            self.activity = text
            self.log.info(text)


def describe(games: list[CardGameRead]) -> str:
    if games[0].hours < READY_HOURS:
        return f'Набираю часы, игр сразу: {len(games)}. Карточки могут не выпадать, пока в игре меньше {READY_HOURS} часов'
    return f'Выбиваю карточки в {games[0].name}, осталось {games[0].drops_left}'
