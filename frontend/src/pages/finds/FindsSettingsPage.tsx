import { GameChoice } from '@/app/GameChoice'
import { SettingsForm } from '@/app/SettingsForm'
import { defineTexts } from '@/i18n'
import { Card, FieldGrid, MoneyField, Note, NumberField } from '@/ui'

import { FindsFrame } from './FindsFrame'
import { useScanTime } from './useScanTime'

const useTexts = defineTexts(
  {
    games: 'Какие игры собирать',
    gamesHint: 'Бот узнаёт, почём предметы покупают и продают, и обновляет цены раз в день. Игры, где нет ничего стоящего, уходят в архив, туда он заглядывает раз в месяц',
    everywhere: 'Все игры маркета',
    everywhereHint: 'И те, что появятся потом. Через прокси весь маркет собирается за несколько часов, без них это недели',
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
    gamesHint: 'The bot finds out at what price items are bought and sold, and updates the prices once a day. Games with nothing worth buying go to the archive, it looks there once a month',
    everywhere: 'All games on the market',
    everywhereHint: 'Including the ones that appear later. Through proxies the whole market takes a few hours, without them it is weeks',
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
  return (
    <FindsFrame>
      <SettingsForm part="parser">
        {({ form, set, errors, settings }) => (
          <>
            <Card title={t.games} hint={t.gamesHint}>
              <GameChoice
                known={settings.games}
                label={t.everywhere}
                hint={t.everywhereHint}
                isEverywhere={form.everywhere}
                onEverywhere={set('everywhere')}
                games={form.games}
                onGames={set('games')}
              />
              {!form.everywhere && form.games.length === 0 && <Note tone="warn">{t.noGames}</Note>}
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
