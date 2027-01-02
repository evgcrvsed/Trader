"""В какие игры «играть», чтобы выпали карточки."""

from datetime import UTC, datetime, timedelta

from schemas.card import CardGameRead
from steam.models import GameOptions

READY_HOURS = 3  # на части аккаунтов карточки начинают выпадать не раньше
MAX_GAMES = 32  # больше одновременно запущенных игр Steam не засчитывает
REFUND_HOURS = 2  # наиграл больше — деньги за игру Steam уже не вернёт
DRY_HOURS = 10  # обычно карточка выпадает раз в полчаса. Если за столько не выпала ни одна, в этой игре что-то не так
ASIDE_TIME = timedelta(days=7)
# Тут карточки дают за траты, а не за часы. А за ботов в TF2 и CS блокируют насовсем
NEVER_PLAY = {GameOptions.TF2.app_id, GameOptions.DOTA2.app_id, GameOptions.CS.app_id}


def choose_games(games: list[CardGameRead]) -> list[CardGameRead]:
    """Карточки выпадают, когда запущена одна игра, а часы идут всем сразу.

    Поэтому игры, где часов хватает, берём по одной. Если таких нет, набираем часы всем вместе.
    """
    ready = [game for game in games if game.hours >= READY_HOURS]
    if ready:
        return [max(ready, key=lambda game: game.hours)]
    return sorted(games, key=lambda game: -game.hours)[:MAX_GAMES]


def can_play(game: CardGameRead, keep_refunds: bool) -> bool:
    """Решение владельца важнее наших осторожностей."""
    if not game.drops_left or is_aside(game) or game.is_allowed is False:
        return False
    return game.is_allowed is True or not (keep_refunds and can_refund(game))


def is_aside(game: CardGameRead) -> bool:
    return game.skip_until is not None and game.skip_until > datetime.now(UTC)


def can_refund(game: CardGameRead) -> bool:
    """Игру ещё можно вернуть. Часы, которые накрутит бот, лишили бы владельца этого права."""
    return game.refund_until is not None and game.refund_until > datetime.now(UTC) and game.hours < REFUND_HOURS
