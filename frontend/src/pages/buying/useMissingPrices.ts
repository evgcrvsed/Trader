import { useParsedGames, useSettings } from '@/api/queries'
import type { BuyingSettings } from '@/api/types'

const SHOWN = 5 // столько игр называем, остальные только считаем

type Chosen = Pick<BuyingSettings, 'everywhere' | 'games'>

/** Цены каких игр закупка ещё не знает. coming — парсер их соберёт, lost — собирать их некому. */
export function useMissingPrices({ everywhere, games: chosen }: Chosen) {
  const settings = useSettings().data
  const games = useParsedGames().data
  if (!settings || !games) return undefined

  const hasPrices = games.some((game) => game.parsed_at)
  const missing = everywhere ? (hasPrices ? [] : games) : games.filter((game) => chosen.includes(game.app_id) && !game.parsed_at)
  const unknown = everywhere ? [] : settings.games.filter((game) => chosen.includes(game.app_id) && !games.some((other) => other.app_id === game.app_id))
  const coming = missing.filter((game) => settings.switches.parser && game.is_queued)
  const lost = [...missing.filter((game) => !coming.includes(game)), ...unknown]
  return { coming: name(coming), lost: name(lost) }
}

const name = (games: { title: string }[]) => {
  const titles = games.slice(0, SHOWN).map((game) => game.title)
  return games.length > SHOWN ? [...titles, `+${games.length - SHOWN}`] : titles
}
