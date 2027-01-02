import { PackageSearch, Power } from 'lucide-react'

import { useSettings, useSwitch } from '@/api/queries'
import type { BuyingSettings } from '@/api/types'
import { defineTexts } from '@/i18n'
import { Button, LinkButton, Note } from '@/ui'

import { useMissingPrices } from './useMissingPrices'

const useTexts = defineTexts(
  {
    title: (games: string) => `Закупке нужны цены, а их никто не собирает: ${games}`,
    off: 'Бот заказывает только предметы с известной ценой. Цены собирает парсер, а он выключен',
    turnOn: 'Включить парсер цен',
    notTicked: 'Бот заказывает только предметы с известной ценой. Отметь эти игры в настройках парсера',
    toParser: 'Настроить парсер',
  },
  {
    title: (games: string) => `Buying needs prices, and nobody collects them: ${games}`,
    off: 'The bot only orders items whose price it knows. The price scanner collects prices, and it is off',
    turnOn: 'Turn the scanner on',
    notTicked: 'The bot only orders items whose price it knows. Tick these games in the scanner settings',
    toParser: 'Set up the scanner',
  },
)

/** Цены собирает парсер, и без него закупка так и не узнает, что заказывать. buying — где собираемся покупать. */
export function NoPrices({ buying }: { buying: BuyingSettings }) {
  const t = useTexts()
  const settings = useSettings().data
  const change = useSwitch()
  const lost = useMissingPrices(buying)?.lost
  if (!settings || !lost?.length) return null

  const isOff = !settings.switches.parser
  return (
    <Note
      tone="warn"
      title={t.title(lost.join(', '))}
      action={
        isOff ? (
          <Button look="main" size="small" icon={Power} isBusy={change.isPending} onClick={() => change.mutate({ name: 'parser', isOn: true })}>
            {t.turnOn}
          </Button>
        ) : (
          <LinkButton to="/finds/settings" size="small" icon={PackageSearch}>
            {t.toParser}
          </LinkButton>
        )
      }
    >
      {isOff ? t.off : t.notTicked}
    </Note>
  )
}
