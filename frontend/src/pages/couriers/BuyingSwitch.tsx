import { useSettings, useSwitch } from '@/api/queries'
import { defineTexts, useFormat } from '@/i18n'
import { Switch } from '@/ui'

import { useBuyingQuestion } from './useBuyingQuestion'

const useTexts = defineTexts(
  {
    label: 'Покупать выгодных без меня',
    limits: (price: string, margin: string, perDay: number) => `Курьер до ${price}, выгода от ${margin}, не больше ${perDay} в день. Деньги спишутся сразу`,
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

/** Разрешить боту тратить деньги. Без поиска покупать нечего, поэтому тогда выключатель можно только выключить. */
export function BuyingSwitch() {
  const t = useTexts()
  const format = useFormat()
  const ask = useBuyingQuestion()
  const change = useSwitch()
  const settings = useSettings().data
  if (!settings) return null

  const { switches, couriers: limits } = settings
  const isOn = switches.courier_buying
  return (
    <Switch
      label={t.label}
      hint={switches.couriers ? t.limits(format.bigMoney(limits.max_price), format.percent(limits.min_margin), limits.per_day) : isOn ? t.idle : t.searchFirst}
      isOn={change.isPending ? change.variables.isOn : isOn}
      disabled={change.isPending || (!switches.couriers && !isOn)}
      onChange={async (next) => (!next || (await ask())) && change.mutate({ name: 'courier_buying', isOn: next })}
    />
  )
}
