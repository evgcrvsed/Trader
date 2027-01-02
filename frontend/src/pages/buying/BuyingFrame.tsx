import { ReceiptText } from 'lucide-react'
import type { ReactNode } from 'react'

import { useSettings } from '@/api/queries'
import type { Orders } from '@/api/types'
import { useEngineHints, useEngineNames } from '@/app/engines'
import { Page } from '@/app/Page'
import { defineTexts } from '@/i18n'
import { LinkButton } from '@/ui'

import { useSwitchQuestion } from './useSwitchQuestion'
import { Warnings } from './Warnings'

const useTexts = defineTexts(
  { standing: 'Стоят в Steam', waiting: 'Ждут очереди', planned: 'Встанут, если включить', settings: 'Настройки', bought: 'Что уже куплено' },
  { standing: 'Standing in Steam', waiting: 'In the queue', planned: 'Ready to place', settings: 'Settings', bought: 'What was bought' },
)

/** Общая рамка закупки: выключатель, вкладки и то, о чём стоит знать на любой из них. */
export function BuyingFrame({ orders, children }: { orders: Orders | undefined; children: ReactNode }) {
  const t = useTexts()
  const names = useEngineNames()
  const hints = useEngineHints()
  const ask = useSwitchQuestion(orders)
  const isOff = useSettings().data?.switches.buying === false

  return (
    <Page
      title={names.buying}
      hint={hints.buying}
      engine="buying"
      beforeSwitch={ask}
      hasOwnState={isOff && Boolean(orders?.standing)} // снимает за собой заявки: об этом скажут предупреждения
      tabs={[
        { to: '/buying', label: t.standing, count: orders?.standing },
        { to: '/buying/waiting', label: isOff ? t.planned : t.waiting, count: orders?.waiting },
        { to: '/buying/settings', label: t.settings },
      ]}
      actions={
        <LinkButton to="/deals?kind=orders" icon={ReceiptText}>
          {t.bought}
        </LinkButton>
      }
    >
      {orders && <Warnings orders={orders} />}
      {children}
    </Page>
  )
}
