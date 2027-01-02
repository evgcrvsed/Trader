import type { ReactNode } from 'react'

import { useEngineHints, useEngineNames } from '@/app/engines'
import { Page } from '@/app/Page'
import { defineTexts } from '@/i18n'

const useTexts = defineTexts({ finds: 'Что выгодно купить', settings: 'Настройки' }, { finds: 'What is worth buying', settings: 'Settings' })

/** Общая рамка парсера цен: выключатель и вкладки. */
export function FindsFrame({ children }: { children: ReactNode }) {
  const t = useTexts()
  const names = useEngineNames()
  const hints = useEngineHints()
  return (
    <Page
      title={names.parser}
      hint={hints.parser}
      engine="parser"
      tabs={[
        { to: '/finds', label: t.finds },
        { to: '/finds/settings', label: t.settings },
      ]}
    >
      {children}
    </Page>
  )
}
