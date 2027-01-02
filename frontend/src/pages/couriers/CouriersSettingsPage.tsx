import { SettingsForm } from '@/app/SettingsForm'
import { defineTexts } from '@/i18n'
import { Card, FieldGrid, MoneyField, NumberField } from '@/ui'

import { CourierBuyingSwitch } from './CourierBuyingSwitch'
import { CouriersFrame } from './CouriersFrame'

const useTexts = defineTexts(
  {
    search: 'Каких курьеров искать',
    maxPrice: 'Не дороже',
    maxPriceHint: 'Курьеров дороже бот не смотрит и не покупает',
    every: 'Смотреть новых раз в',
    minutes: 'мин',
    everyHint: 'Выгодных быстро разбирают, поэтому лучше почаще. Но один обход занимает около минуты, и остальные дела в это время ждут',
    buying: 'Покупки без твоего участия',
    minMargin: 'Заработок не меньше',
    minMarginHint: 'Сколько останется от самого дорогого гема, когда вычтем курьера, молот и комиссию Steam. Процент от потраченного',
    perDay: 'Покупать в день не больше',
    perDayHint: 'Гемы из каждого вынимать тебе, поэтому начни с одного',
    pieces: 'шт.',
  },
  {
    search: 'Which couriers to look for',
    maxPrice: 'Price at most',
    maxPriceHint: 'The bot does not look at more expensive couriers and does not buy them',
    every: 'Look for new ones every',
    minutes: 'min',
    everyHint: 'Good ones go fast, so the more often the better. But one round takes about a minute, and the other tasks wait meanwhile',
    buying: 'Buying without asking you',
    minMargin: 'Profit of at least',
    minMarginHint: 'What is left of the most expensive gem after the courier, the hammer and the Steam fee. A percent of what was spent',
    perDay: 'Buy per day, at most',
    perDayHint: 'You take the gems out of each one yourself, so start with one',
    pieces: 'pcs',
  },
)

/** Правила поиска курьеров и пределы для покупок. */
export function CouriersSettingsPage() {
  const t = useTexts()
  return (
    <CouriersFrame>
      <SettingsForm part="couriers">
        {({ form, set, errors }) => (
          <>
            <Card title={t.search}>
              <FieldGrid>
                <MoneyField label={t.maxPrice} hint={t.maxPriceHint} error={errors.max_price} value={form.max_price} onChange={set('max_price')} />
                <NumberField label={t.every} unit={t.minutes} hint={t.everyHint} error={errors.every} value={form.every} onChange={set('every')} />
              </FieldGrid>
            </Card>
            <Card title={t.buying}>
              <CourierBuyingSwitch />
              <FieldGrid>
                <NumberField label={t.minMargin} unit="%" hint={t.minMarginHint} error={errors.min_margin} value={form.min_margin} onChange={set('min_margin')} />
                <NumberField label={t.perDay} unit={t.pieces} hint={t.perDayHint} error={errors.per_day} value={form.per_day} onChange={set('per_day')} />
              </FieldGrid>
            </Card>
          </>
        )}
      </SettingsForm>
    </CouriersFrame>
  )
}
