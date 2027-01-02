import { useEffect, useRef } from 'react'

import type { ParsedGame } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { GameImage, Progress } from '@/ui'

import css from './GameCards.module.css'
import { countChecked, type GameState } from './useGameStates'

const COLORS: Record<GameState, string> = { collected: 'var(--good)', now: 'var(--accent)', waiting: 'var(--muted)', stopped: 'var(--muted)' }

const useTexts = defineTexts(
  {
    progress: (title: string) => `Сколько предметов ${title} уже проверено`,
    collected: (date: string) => `Собрана ${date}`,
    now: (done: number, total: number) => `Собираю: ${ru.number(done)} из ${ru.number(total)}`,
    begun: 'Собираю',
    waiting: 'Ждёт очереди',
    untouched: 'Ещё не собрана',
    part: (done: number, total: number) => `${ru.number(done)} из ${ru.number(total)}`,
    stopped: (part: string) => `Проверено ${part}`,
  },
  {
    progress: (title: string) => `How many items of ${title} are already checked`,
    collected: (date: string) => `Collected ${date}`,
    now: (done: number, total: number) => `Collecting: ${en.number(done)} of ${en.number(total)}`,
    begun: 'Collecting',
    waiting: 'In the queue',
    untouched: 'Not collected yet',
    part: (done: number, total: number) => `${en.number(done)} of ${en.number(total)}`,
    stopped: (part: string) => `Checked ${part}`,
  },
)

interface GameCardsProps {
  games: ParsedGame[]
  getState: (game: ParsedGame) => GameState
  chosen: ParsedGame
  onChoose: (appId: string) => void
}

/** Игры парсера: насколько каждая собрана. Нажал — ниже то, что в ней выгодно купить. */
export function GameCards({ games, getState, chosen, onChoose }: GameCardsProps) {
  const t = useTexts()
  const format = useFormat()
  const pressed = useRef<HTMLLIElement>(null)
  useEffect(() => {
    pressed.current?.scrollIntoView({ block: 'nearest', inline: 'center' }) // на телефоне ряд листается вбок
  }, [chosen.app_id])

  const describe = (game: ParsedGame) => {
    const state = getState(game)
    if (state === 'collected') return t.collected(format.date(game.parsed_at!))
    if (state === 'now') return game.total > 0 ? t.now(game.done, game.total) : t.begun
    const part = game.done > 0 && t.part(game.done, game.total)
    if (state === 'waiting') return part ? `${t.waiting}: ${part}` : t.waiting
    return part ? t.stopped(part) : t.untouched
  }

  return (
    <ul className={css.games}>
      {games.map((game) => (
        <li key={game.app_id} ref={game === chosen ? pressed : undefined}>
          <button type="button" className={css.game} aria-pressed={game === chosen} onClick={() => onChoose(game.app_id)}>
            <GameImage appId={game.app_id} />
            <span className={css.title}>
              {game.title}
              {game.note && <small>{game.note}</small>}
            </span>
            <span className={css.state}>
              <Progress value={countChecked(game)} total={game.total} label={t.progress(game.title)} color={COLORS[getState(game)]} />
              <small>{describe(game)}</small>
            </span>
          </button>
        </li>
      ))}
    </ul>
  )
}
