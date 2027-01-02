import { SettingsForm } from '@/app/SettingsForm'
import { defineTexts } from '@/i18n'
import { Card, FieldGrid, GamePicker, MoneyField, Note, NumberField } from '@/ui'

import { FindsFrame } from './FindsFrame'

const STEAM = '753' // карточек и фонов сотни тысяч: парсер занимался бы ими неделями

const useTexts = defineTexts(
  {
    games: 'Какие игры собирать',
    gamesHint: 'Бот узнаёт, почём покупают и продают предметы этих игр. В TF2 он смотрит только скины оружия: на остальном перепродажа не окупалась',
    pick: 'Отметь игры',
    noGames: 'Не отмечено ни одной игры, собирать нечего',
    items: 'Какие предметы смотреть',
    minPrice: 'Предметы от',
    minPriceHint: 'На том, что дешевле, заработок копеечный',
    maxPrice: 'Предметы до',
    maxPriceHint: 'Дороже бот не смотрит, а значит, и не купит',
    portion: 'Сначала проверить в каждой игре',
    pieces: 'шт.',
    portionHint: 'Потом бот пойдёт туда, где выгодное попадалось чаще. На 300 предметов уходит около получаса',
  },
  {
    games: 'Which games to scan',
    gamesHint: 'The bot finds out at what price the items of these games are bought and sold. In TF2 it looks at weapon skins only: reselling the rest did not pay off',
    pick: 'Tick the games',
    noGames: 'No game is ticked, there is nothing to scan',
    items: 'Which items to look at',
    minPrice: 'Items from',
    minPriceHint: 'Cheaper items bring only kopecks',
    maxPrice: 'Items up to',
    maxPriceHint: 'The bot does not look above it, so it will not buy above it either',
    portion: 'First check in each game',
    pieces: 'pcs',
    portionHint: 'Then the bot goes where good deals came up more often. 300 items take about half an hour',
  },
)

/** Что и сколько собирает парсер. */
export function FindsSettingsPage() {
  const t = useTexts()
  return (
    <FindsFrame>
      <SettingsForm part="parser">
        {({ form, set, errors, settings }) => (
          <>
            <Card title={t.games} hint={t.gamesHint}>
              <GamePicker label={t.pick} games={settings.games.filter((game) => game.app_id !== STEAM)} value={form.games} onChange={set('games')} canAdd />
              {form.games.length === 0 && <Note tone="warn">{t.noGames}</Note>}
            </Card>
            <Card title={t.items}>
              <FieldGrid>
                <MoneyField label={t.minPrice} hint={t.minPriceHint} error={errors.min_price} value={form.min_price} onChange={set('min_price')} />
                <MoneyField label={t.maxPrice} hint={t.maxPriceHint} error={errors.max_price} value={form.max_price} onChange={set('max_price')} />
                <NumberField label={t.portion} unit={t.pieces} hint={t.portionHint} error={errors.portion} value={form.portion} onChange={set('portion')} />
              </FieldGrid>
            </Card>
          </>
        )}
      </SettingsForm>
    </FindsFrame>
  )
}
