import { SettingsForm } from '@/app/SettingsForm'
import { defineTexts } from '@/i18n'
import { Card, FieldGrid, MoneyField, NumberField } from '@/ui'

import { BargainsFrame } from './BargainsFrame'

const useTexts = defineTexts(
  {
    title: 'Какие игры смотреть',
    price: 'Игра не дороже',
    priceHint: 'Карточки редко стоят больше 100 ₽ с игры, поэтому дорогие игры ими не окупаются. Чем выше предел, тем дольше поиск',
    profit: 'Заработок не меньше',
    profitHint: 'Для игр выгоднее этого бот отдельно смотрит, почём их карточки на самом деле покупают',
    every: 'Искать заново раз в',
    everyHint: 'Скидки и цены карточек за день меняются мало',
    hours: 'ч',
  },
  {
    title: 'Which games to look at',
    price: 'The game costs up to',
    priceHint: 'Cards rarely bring more than 100 ₽ a game, so dear games do not pay off. The higher the limit, the longer the search',
    profit: 'Profit of at least',
    profitHint: 'For games better than this the bot also checks what people really pay for the cards',
    every: 'Search again every',
    everyHint: 'Discounts and card prices change little in a day',
    hours: 'h',
  },
)

export function BargainsSettingsPage() {
  const t = useTexts()
  return (
    <BargainsFrame>
      <SettingsForm part="bargains">
        {({ form, set, errors }) => (
          <Card title={t.title}>
            <FieldGrid>
              <MoneyField label={t.price} hint={t.priceHint} error={errors.max_price} value={form.max_price} onChange={set('max_price')} />
              <MoneyField label={t.profit} hint={t.profitHint} error={errors.min_profit} value={form.min_profit} onChange={set('min_profit')} />
              <NumberField label={t.every} hint={t.everyHint} error={errors.every} value={form.every} onChange={set('every')} unit={t.hours} />
            </FieldGrid>
          </Card>
        )}
      </SettingsForm>
    </BargainsFrame>
  )
}
