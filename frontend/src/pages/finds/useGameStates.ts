import { useSettings, useStatus } from '@/api/queries'
import type { ParsedGame } from '@/api/types'

/** now — бот собирает её сейчас, waiting — ждёт очереди, stopped — её никто не собирает */
export type GameState = 'collected' | 'now' | 'waiting' | 'stopped'

/** Сколько предметов игры уже проверено: у собранной счётчик начинается заново. */
export const countChecked = (game: ParsedGame) => (game.parsed_at ? game.total : game.done)

/** Что сейчас с каждой игрой. */
export function useGameStates() {
  const isRunning = useStatus().data?.is_on
  const isOn = useSettings().data?.switches.parser
  return (game: ParsedGame): GameState => {
    if (game.parsed_at) return 'collected'
    if (!isRunning || !isOn || !game.is_queued) return 'stopped'
    return game.is_current ? 'now' : 'waiting'
  }
}
