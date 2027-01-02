import type { ReactNode } from 'react'

import { useLots, useSettings, useSkipped } from '@/api/queries'
import { useEngineHints, useEngineNames } from '@/app/engines'
import { Page } from '@/app/Page'
import { useSellingQuestion } from '@/app/useSellingQuestion'
import { defineTexts } from '@/i18n'

import { countLots } from './lots'

const useTexts = defineTexts(
  {
    onSale: 'На продаже',
    skipped: 'Пока не продаём',
    settings: 'Настройки',
    left: (hint: string) => `${hint}. Пока выключено, выставленное раньше продаётся по старым ценам`,
  },
  {
    onSale: 'On sale',
    skipped: 'Not selling yet',
    settings: 'Settings',
    left: (hint: string) => `${hint}. While it is off, what was listed before sells at the old prices`,
  },
)

/** Общая рамка раздела: выключатель продажи и вкладки. */
export function SellingFrame({ children }: { children: ReactNode }) {
  const t = useTexts()
  const names = useEngineNames()
  const hints = useEngineHints()
  const ask = useSellingQuestion()
  const settings = useSettings().data
  const lots = useLots().data
  const skipped = useSkipped().data

  return (
    <Page
      title={names.selling}
      hint={settings?.switches.selling === false && lots?.length ? t.left(hints.selling) : hints.selling}
      engine="selling"
      beforeSwitch={async (isOn) => !isOn || ask()}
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
