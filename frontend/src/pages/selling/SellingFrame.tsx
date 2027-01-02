import type { ReactNode } from 'react'

import { useLots, useSettings, useSkipped } from '@/api/queries'
import { useEngineHints, useEngineNames } from '@/app/engines'
import { Page } from '@/app/Page'
import { defineTexts } from '@/i18n'
import { useConfirm } from '@/ui'

import { countLots } from './lots'

const useTexts = defineTexts(
  {
    onSale: 'На продаже',
    skipped: 'Пока не продаём',
    settings: 'Настройки',
    left: (hint: string) => `${hint}. Пока выключено, выставленное раньше продаётся по старым ценам`,
    askTitle: 'Включить продажу?',
    askText: (games: string) =>
      `Бот выставит на маркет всё, что можно продать, из твоего инвентаря: ${games}.\n\nЕсли предметы какой-то игры хочешь оставить себе, сначала сними с неё отметку в настройках продажи.`,
    ask: 'Включить продажу',
  },
  {
    onSale: 'On sale',
    skipped: 'Not selling yet',
    settings: 'Settings',
    left: (hint: string) => `${hint}. While it is off, what was listed before sells at the old prices`,
    askTitle: 'Turn selling on?',
    askText: (games: string) =>
      `The bot will list everything that can be sold from your inventory: ${games}.\n\nIf you want to keep the items of some game, untick it in the selling settings first.`,
    ask: 'Turn selling on',
  },
)

/** Общая рамка раздела: выключатель продажи и вкладки. */
export function SellingFrame({ children }: { children: ReactNode }) {
  const t = useTexts()
  const names = useEngineNames()
  const hints = useEngineHints()
  const confirm = useConfirm()
  const settings = useSettings().data
  const lots = useLots().data
  const skipped = useSkipped().data
  const games = settings?.games.filter((game) => settings.selling.games.includes(game.app_id)).map((game) => game.title) ?? []

  // Проданное не вернуть, поэтому перед включением говорим, что именно бот станет продавать
  const ask = async (isOn: boolean) => !isOn || !games.length || confirm({ title: t.askTitle, text: t.askText(games.join(', ')), confirm: t.ask })

  return (
    <Page
      title={names.selling}
      hint={settings?.switches.selling === false && lots?.length ? t.left(hints.selling) : hints.selling}
      engine="selling"
      beforeSwitch={ask}
      tabs={[
        { to: '/selling', label: t.onSale, count: lots && countLots(lots) },
        { to: '/selling/skipped', label: t.skipped, count: skipped?.length },
        { to: '/selling/settings', label: t.settings },
      ]}
    >
      {children}
    </Page>
  )
}
