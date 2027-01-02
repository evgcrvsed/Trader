import type { ReactNode } from 'react'

import { useEngineHints, useEngineNames } from '@/app/engines'
import { Page } from '@/app/Page'
import { defineTexts } from '@/i18n'

const useTexts = defineTexts({ games: 'Что купить', settings: 'Настройки' }, { games: 'What to buy', settings: 'Settings' })

/** Общая рамка раздела: заголовок, выключатель и вкладки. */
export function BargainsFrame({ children }: { children: ReactNode }) {
  const t = useTexts()
  return (
    <Page
      title={useEngineNames().bargains}
      hint={useEngineHints().bargains}
      engine="bargains"
      tabs={[
        { to: '/bargains', label: t.games },
        { to: '/bargains/settings', label: t.settings },
      ]}
    >
      {children}
    </Page>
  )
}
