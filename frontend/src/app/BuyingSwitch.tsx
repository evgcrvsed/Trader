import { useSettings, useSwitch } from '@/api/queries'
import type { Switchable } from '@/api/types'
import { Switch } from '@/ui'

interface BuyingSwitchProps {
  name: Extract<Switchable, 'courier_buying' | 'bargain_buying'>
  search: Extract<Switchable, 'couriers' | 'bargains'> // кто ищет, что купить
  label: string
  limits: string // на что и сколько бот потратит
  searchFirst: string // поиск выключен, включать покупки рано
  idle: string // покупки разрешены, но поиск выключен
  ask: () => Promise<boolean>
}

/** Разрешить боту тратить деньги. Без поиска покупать нечего, поэтому тогда выключатель можно только выключить. */
export function BuyingSwitch({ name, search, label, limits, searchFirst, idle, ask }: BuyingSwitchProps) {
  const change = useSwitch()
  const switches = useSettings().data?.switches
  if (!switches) return null

  const isOn = switches[name]
  return (
    <Switch
      label={label}
      hint={switches[search] ? limits : isOn ? idle : searchFirst}
      isOn={change.isPending ? change.variables.isOn : isOn}
      disabled={change.isPending || (!switches[search] && !isOn)}
      onChange={async (next) => (!next || (await ask())) && change.mutate({ name, isOn: next })}
    />
  )
}
