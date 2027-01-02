import type { ReactNode } from 'react'

import { useSettings } from '@/api/queries'
import { useEngineHints, useEngineNames } from '@/app/engines'
import { Page } from '@/app/Page'
import { defineTexts } from '@/i18n'

import { useBuyingQuestion } from './useBuyingQuestion'

const useTexts = defineTexts(
  { games: 'Что купить', bought: 'Куплено', settings: 'Настройки' },
  { games: 'What to buy', bought: 'Bought', settings: 'Settings' },
)

/** Общая рамка раздела: заголовок, выключатель и вкладки. */
export function BargainsFrame({ children }: { children: ReactNode }) {
  const t = useTexts()
  const ask = useBuyingQuestion()
  const switches = useSettings().data?.switches
  return (
    <Page
      title={useEngineNames().bargains}
      hint={useEngineHints().bargains}
      engine="bargains"
      beforeSwitch={async (isOn) => !isOn || !switches?.bargain_buying || ask(true)}
      tabs={[
        { to: '/bargains', label: t.games },
        { to: '/bargains/bought', label: t.bought },
        { to: '/bargains/settings', label: t.settings },
      ]}
    >
      {children}
    </Page>
  )
}
