import type { ParsedGame } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'

import css from './GameHeader.module.css'
import { RestartButton } from './RestartButton'
import type { GameState } from './useGameStates'
import { useScanTime } from './useScanTime'

const useTexts = defineTexts(
  {
    title: (game: string) => `Что выгодно купить в ${game}`,
    collected: (date: string) => `Цены собраны ${date}, с тех пор могли измениться`,
    begun: 'Бот как раз взялся за эту игру, первые цены появятся через несколько минут',
    left: (count: number, time: string) => `Список ещё пополнится: осталось проверить ${ru.count(count, 'предмет', 'предмета', 'предметов')}, это не меньше ${time}`,
    waiting: 'Проверена только часть. Остальное бот соберёт, когда дойдёт очередь',
    untouched: 'Свежие цены бот узнает, когда дойдёт очередь',
    stopped: 'Проверена только часть, остальное сейчас никто не собирает',
    abandoned: 'Цены этой игры сейчас никто не собирает',
  },
  {
    title: (game: string) => `What is worth buying in ${game}`,
    collected: (date: string) => `The prices were collected on ${date} and may have changed since`,
    begun: 'The bot has just started on this game, the first prices will come in a few minutes',
    left: (count: number, time: string) => `The list will grow: ${en.count(count, 'item is', 'items are')} still to check, at least ${time}`,
    waiting: 'Only a part is checked. The bot will collect the rest when its turn comes',
    untouched: 'The bot will get fresh prices when its turn comes',
    stopped: 'Only a part is checked, and nobody collects the rest now',
    abandoned: 'Nobody collects the prices of this game now',
  },
)

/** Насколько можно верить списку ниже: вся ли игра собрана и когда. */
export function GameHeader({ game, state }: { game: ParsedGame; state: GameState }) {
  const t = useTexts()
  const format = useFormat()
  const { getTime } = useScanTime()
  const left = game.total - game.done
  const describe = () => {
    if (game.parsed_at) return t.collected(format.date(game.parsed_at))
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
