import { useSettings } from '@/api/queries'
import { BuyingSwitch } from '@/app/BuyingSwitch'
import { defineTexts, useFormat } from '@/i18n'

import { useBuyingQuestion } from './useBuyingQuestion'

const useTexts = defineTexts(
  {
    label: 'Покупать игры без меня',
    limits: (price: string, limit: string) => `Игры до ${price}, за неделю не больше чем на ${limit}. Деньги спишутся с баланса Steam сразу`,
    spent: (spent: string) => `. За последние семь дней потрачено ${spent}`,
    searchFirst: 'Сначала включи поиск выгодных игр',
    idle: 'Поиск выключен, поэтому сейчас ничего не купит',
  },
  {
    label: 'Buy games without me',
    limits: (price: string, limit: string) => `Games up to ${price}, no more than ${limit} a week. The money is taken from your Steam balance at once`,
    spent: (spent: string) => `. Spent over the last seven days: ${spent}`,
    searchFirst: 'Turn the search on first',
    idle: 'The search is off, so it will not buy anything now',
  },
)

/** Разрешить боту самому покупать игры. spent — сколько он на них уже потратил за неделю. */
export function GameBuyingSwitch({ spent = 0 }: { spent?: number }) {
  const t = useTexts()
  const format = useFormat()
  const ask = useBuyingQuestion()
  const limits = useSettings().data?.bargains
  if (!limits) return null
  return (
    <BuyingSwitch
      name="bargain_buying"
      search="bargains"
      label={t.label}
      limits={t.limits(format.bigMoney(limits.max_price), format.bigMoney(limits.week_limit)) + (spent > 0 ? t.spent(format.bigMoney(spent)) : '')}
      searchFirst={t.searchFirst}
      idle={t.idle}
      ask={ask}
    />
  )
}
