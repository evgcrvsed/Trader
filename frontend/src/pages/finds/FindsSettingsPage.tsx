import { useMarketGames } from '@/api/queries'
import type { Settings } from '@/api/types'
import { STEAM } from '@/app/engines'
import { SettingsForm } from '@/app/SettingsForm'
import { defineTexts, en, ru } from '@/i18n'
import { Card, FieldGrid, GamePicker, MoneyField, Note, NumberField, Skeleton } from '@/ui'

import { FindsFrame } from './FindsFrame'
import { useScanTime } from './useScanTime'

const useTexts = defineTexts(
  {
    games: 'Какие игры собирать',
    gamesHint:
      'Тут все игры, у которых есть предметы на маркете. Бот узнаёт, почём их покупают и продают. Через прокси весь маркет собирается за несколько часов, без них это недели',
    pick: 'Отметь игры',
    steam: 'карточки, фоны, смайлы',
    itemsCount: (count: number) => ru.count(count, 'предмет', 'предмета', 'предметов'),
    noGames: 'Не отмечено ни одной игры, собирать нечего',
    items: 'Какие предметы смотреть',
    minPrice: 'Предметы от',
    minPriceHint: 'На том, что дешевле, заработок копеечный',
    maxPrice: 'Предметы до',
    maxPriceHint: 'Дороже бот не смотрит, а значит, и не купит',
    portion: 'Сначала проверить в каждой игре',
    pieces: 'шт.',
    portionHint: (time: string) => `Потом бот пойдёт туда, где выгодное попадалось чаще. На одну игру уйдёт ${time}`,
  },
  {
    games: 'Which games to scan',
    gamesHint:
      'These are all the games with items on the market. The bot finds out at what price they are bought and sold. Through proxies the whole market takes a few hours, without them it is weeks',
    pick: 'Tick the games',
    steam: 'cards, backgrounds, emoticons',
    itemsCount: (count: number) => en.count(count, 'item', 'items'),
    noGames: 'No game is ticked, there is nothing to scan',
    items: 'Which items to look at',
    minPrice: 'Items from',
    minPriceHint: 'Cheaper items bring only kopecks',
    maxPrice: 'Items up to',
    maxPriceHint: 'The bot does not look at more expensive ones, so it will not buy them either',
    portion: 'First check in each game',
    pieces: 'pcs',
    portionHint: (time: string) => `Then the bot goes where good deals came up more often. One game takes ${time}`,
  },
)

/** Что и сколько собирает парсер. */
export function FindsSettingsPage() {
  const t = useTexts()
  const { getTime } = useScanTime()
  const market = useMarketGames()
  const sizes = new Map(market.data?.map((game) => [game.app_id, game.items]))
  /** Знакомые боту игры, а за ними все остальные с маркета. */
  const getGames = (known: Settings['games']) => {
    const others = (market.data ?? []).filter((game) => !known.some((other) => other.app_id === game.app_id))
    return [...known, ...others].map(({ app_id, title }) => {
      const size = sizes.get(app_id)
      return { app_id, title, note: app_id === STEAM ? t.steam : size ? t.itemsCount(size) : undefined }
    })
  }
  return (
    <FindsFrame>
      <SettingsForm part="parser">
        {({ form, set, errors, settings }) => (
          <>
            <Card title={t.games} hint={t.gamesHint}>
              {market.isPending ? (
                <Skeleton lines={6} />
              ) : (
                <GamePicker label={t.pick} games={getGames(settings.games)} value={form.games} onChange={set('games')} canAdd />
              )}
              {form.games.length === 0 && <Note tone="warn">{t.noGames}</Note>}
            </Card>
            <Card title={t.items}>
              <FieldGrid>
                <MoneyField label={t.minPrice} hint={t.minPriceHint} error={errors.min_price} value={form.min_price} onChange={set('min_price')} />
                <MoneyField label={t.maxPrice} hint={t.maxPriceHint} error={errors.max_price} value={form.max_price} onChange={set('max_price')} />
                <NumberField label={t.portion} unit={t.pieces} hint={t.portionHint(getTime(form.portion))} error={errors.portion} value={form.portion} onChange={set('portion')} />
              </FieldGrid>
            </Card>
          </>
        )}
      </SettingsForm>
    </FindsFrame>
  )
}
