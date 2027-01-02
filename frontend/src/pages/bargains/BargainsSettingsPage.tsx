import { SettingsForm } from '@/app/SettingsForm'
import { defineTexts } from '@/i18n'
import { Card, FieldGrid, MoneyField, NumberField } from '@/ui'

import { BargainsFrame } from './BargainsFrame'
import { GameBuyingSwitch } from './GameBuyingSwitch'

const useTexts = defineTexts(
  {
    title: 'Какие игры смотреть',
    price: 'Игра не дороже',
    priceHint: 'Карточки редко приносят больше 100 ₽ с игры, поэтому дорогие игры ими почти не окупаются',
    profit: 'Заработок не меньше',
    profitHint: 'И не меньше 30% от цены игры. Остальные бот не советует, их видно среди «всех проверенных»',
    every: 'Искать заново раз в',
    everyHint: 'Скидки и цены карточек за день меняются мало',
    hours: 'ч',
    buying: 'Покупки без твоего участия',
    week: 'Тратить за неделю не больше',
    weekHint: 'Это предел только для самого бота. То, что купишь по кнопке, в него не входит',
  },
  {
    title: 'Which games to look at',
    price: 'The game costs up to',
    priceHint: 'Cards rarely bring more than 100 ₽ a game, so expensive games hardly ever pay off',
    profit: 'Profit of at least',
    profitHint: 'And at least 30% of the price. Other games are not recommended, see them under “all checked”',
    every: 'Search again every',
    everyHint: 'Discounts and card prices change little in a day',
    hours: 'h',
    buying: 'Buying without asking you',
    week: 'Spend per week, at most',
    weekHint: 'This limit is only for the bot itself. What you buy with the button does not count',
  },
)

export function BargainsSettingsPage() {
  const t = useTexts()
  return (
    <BargainsFrame>
      <SettingsForm part="bargains">
        {({ form, set, errors }) => (
          <>
            <Card title={t.title}>
              <FieldGrid>
                <MoneyField label={t.price} hint={t.priceHint} error={errors.max_price} value={form.max_price} onChange={set('max_price')} />
                <MoneyField label={t.profit} hint={t.profitHint} error={errors.min_profit} value={form.min_profit} onChange={set('min_profit')} />
                <NumberField label={t.every} hint={t.everyHint} error={errors.every} value={form.every} onChange={set('every')} unit={t.hours} />
              </FieldGrid>
            </Card>
            <Card title={t.buying}>
              <GameBuyingSwitch />
              <FieldGrid>
                <MoneyField label={t.week} hint={t.weekHint} error={errors.week_limit} value={form.week_limit} onChange={set('week_limit')} />
              </FieldGrid>
            </Card>
          </>
        )}
      </SettingsForm>
    </BargainsFrame>
  )
}
