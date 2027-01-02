import { useSettings } from '@/api/queries'
import { BuyingSwitch } from '@/app/BuyingSwitch'
import { defineTexts, useFormat } from '@/i18n'

import { useBuyingQuestion } from './useBuyingQuestion'

const useTexts = defineTexts(
  {
    label: 'Покупать выгодных без меня',
    limits: (price: string, margin: string, perDay: number) => `Курьер до ${price}, заработок от ${margin}, не больше ${perDay} в день. Деньги спишутся сразу`,
    searchFirst: 'Сначала включи поиск курьеров',
    idle: 'Поиск курьеров выключен, поэтому сейчас ничего не купит',
  },
  {
    label: 'Buy profitable ones without me',
    limits: (price: string, margin: string, perDay: number) => `A courier up to ${price}, a profit from ${margin}, no more than ${perDay} a day. The money is taken at once`,
    searchFirst: 'Turn the courier search on first',
    idle: 'The courier search is off, so it will not buy anything now',
  },
)

/** Разрешить боту самому покупать курьеров. */
export function CourierBuyingSwitch() {
  const t = useTexts()
  const format = useFormat()
  const ask = useBuyingQuestion()
  const limits = useSettings().data?.couriers
  if (!limits) return null
  return (
    <BuyingSwitch
      name="courier_buying"
      search="couriers"
      label={t.label}
      limits={t.limits(format.bigMoney(limits.max_price), format.percent(limits.min_margin), limits.per_day)}
      searchFirst={t.searchFirst}
      idle={t.idle}
      ask={ask}
    />
  )
}
