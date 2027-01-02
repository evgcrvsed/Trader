import type { ParsedGame } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'

import css from './GameHeader.module.css'
import { RestartButton } from './RestartButton'
import type { GameState } from './useGameStates'
import { useScanTime } from './useScanTime'

const useTexts = defineTexts(
  {
    titleAll: 'Что выгодно купить во всех играх',
    whole: (count: number) => `Собраны все: ${ru.count(count, 'игра', 'игры', 'игр')}. Цены обновляются раз в день`,
    partly: (done: number, total: number) => `Собрано игр: ${ru.number(done)} из ${ru.number(total)}. Список пополняется сам`,
    title: (game: string) => `Что выгодно купить в ${game}`,
    collected: (date: string) => `Цены собраны ${date}, обновляются раз в день`,
    archived: (date: string) => `Ничего стоящего тут нет, поэтому игра в архиве. Проверял ${date}, загляну снова через месяц`,
    begun: 'Бот как раз взялся за эту игру, первые цены появятся через несколько минут',
    left: (count: number, time: string) => `Список ещё пополнится: осталось проверить ${ru.count(count, 'предмет', 'предмета', 'предметов')}, это ${time}`,
    waiting: 'Проверена только часть. Остальное бот соберёт, когда дойдёт очередь',
    untouched: 'Свежие цены бот узнает, когда дойдёт очередь',
    stopped: 'Проверена только часть, остальное сейчас никто не собирает',
    abandoned: 'Цены этой игры сейчас никто не собирает',
  },
  {
    titleAll: 'What is worth buying across all games',
    whole: (count: number) => `All collected: ${en.count(count, 'game', 'games')}. The prices are updated once a day`,
    partly: (done: number, total: number) => `Games collected: ${en.number(done)} of ${en.number(total)}. The list grows by itself`,
    title: (game: string) => `What is worth buying in ${game}`,
    collected: (date: string) => `The prices were collected on ${date}, they are updated once a day`,
    archived: (date: string) => `Nothing is worth buying here, so the game is in the archive. Checked on ${date}, the bot will look again in a month`,
    begun: 'The bot has just started on this game, the first prices will come in a few minutes',
    left: (count: number, time: string) => `The list will grow: ${en.count(count, 'item is', 'items are')} still to check, ${time}`,
    waiting: 'Only a part is checked. The bot will collect the rest when its turn comes',
    untouched: 'The bot will get fresh prices when its turn comes',
    stopped: 'Only a part is checked, and nobody is collecting the rest now',
    abandoned: 'Nobody is collecting the prices of this game now',
  },
)

/** То же самое сразу обо всех играх. */
export function AllGamesHeader({ games }: { games: ParsedGame[] }) {
  const t = useTexts()
  const done = games.filter((game) => game.parsed_at).length
  return (
    <div className={css.header}>
      <div>
        <h2>{t.titleAll}</h2>
        <p>{done === games.length ? t.whole(done) : t.partly(done, games.length)}</p>
      </div>
    </div>
  )
}

/** Насколько можно верить списку ниже: вся ли игра собрана и когда. */
export function GameHeader({ game, state }: { game: ParsedGame; state: GameState }) {
  const t = useTexts()
  const format = useFormat()
  const { getTime } = useScanTime()
  const left = game.total - game.done
  const describe = () => {
    if (game.parsed_at) return (game.is_archived ? t.archived : t.collected)(format.date(game.parsed_at))
    if (state === 'now') return left > 0 ? t.left(left, getTime(left)) : t.begun
    if (state === 'waiting') return game.done > 0 ? t.waiting : t.untouched
    return game.done > 0 ? t.stopped : t.abandoned
  }
  return (
    <div className={css.header}>
      <div>
        <h2>{t.title(game.title)}</h2>
        <p>{describe()}</p>
      </div>
      {game.parsed_at && game.is_queued && <RestartButton game={game} />}
    </div>
  )
}
