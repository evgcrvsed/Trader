import { useMarketGames } from '@/api/queries'
import type { Settings } from '@/api/types'
import { STEAM } from '@/app/engines'
import { defineTexts, en, ru } from '@/i18n'
import { GamePicker, Skeleton, Switch } from '@/ui'

const useTexts = defineTexts(
  {
    pick: 'Отметь игры',
    steam: 'карточки, фоны, смайлы',
    items: (count: number) => ru.count(count, 'предмет', 'предмета', 'предметов'),
  },
  {
    pick: 'Tick the games',
    steam: 'cards, backgrounds, emoticons',
    items: (count: number) => en.count(count, 'item', 'items'),
  },
)

interface GameChoiceProps {
  known: Settings['games'] // знакомые боту игры стоят первыми, за ними все остальные с маркета
  label: string
  hint: string
  isEverywhere: boolean
  onEverywhere: (isEverywhere: boolean) => void
  games: string[]
  onGames: (games: string[]) => void
}

/** В каких играх работать: во всех сразу или только в отмеченных. */
export function GameChoice({ known, label, hint, isEverywhere, onEverywhere, games, onGames }: GameChoiceProps) {
  const t = useTexts()
  const market = useMarketGames()
  const sizes = new Map(market.data?.map((game) => [game.app_id, game.items]))
  const others = (market.data ?? []).filter((game) => !known.some((other) => other.app_id === game.app_id))
  const all = [...known, ...others].map(({ app_id, title }) => {
    const size = sizes.get(app_id)
    return { app_id, title, note: app_id === STEAM ? t.steam : size ? t.items(size) : undefined }
  })
  return (
    <>
      <Switch label={label} hint={hint} isOn={isEverywhere} onChange={onEverywhere} />
      {!isEverywhere && (market.isPending ? <Skeleton lines={6} /> : <GamePicker label={t.pick} games={all} value={games} onChange={onGames} canAdd />)}
    </>
  )
}
