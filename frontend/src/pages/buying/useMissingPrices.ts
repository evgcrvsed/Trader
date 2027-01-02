import { useParsedGames, useSettings } from '@/api/queries'

/** Цены каких из этих игр закупка ещё не знает. coming — парсер их соберёт, lost — собирать их некому. */
export function useMissingPrices(chosen: string[]) {
  const settings = useSettings().data
  const games = useParsedGames().data
  if (!settings || !games) return undefined

  const find = (appId: string) => games.find((game) => game.app_id === appId)
  const isComing = (appId: string) => Boolean(settings.switches.parser && find(appId)?.is_queued)
  const missing = settings.games.filter((game) => chosen.includes(game.app_id) && !find(game.app_id)?.parsed_at)
  return {
    coming: missing.filter((game) => isComing(game.app_id)).map((game) => game.title),
    lost: missing.filter((game) => !isComing(game.app_id)).map((game) => game.title),
  }
}
