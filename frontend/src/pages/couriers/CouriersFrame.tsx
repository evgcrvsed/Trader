import type { ReactNode } from 'react'

import { useCouriers, useSettings } from '@/api/queries'
import { DOTA, useEngineHints, useEngineNames } from '@/app/engines'
import { Page } from '@/app/Page'
import { SellButton } from '@/app/SellButton'
import { defineTexts } from '@/i18n'
import { Note } from '@/ui'

import { useBuyingQuestion } from './useBuyingQuestion'

const useTexts = defineTexts(
  {
    good: 'Выгодные',
    settings: 'Настройки',
    notSold: 'Гемы сами не продаются',
    notTicked: 'Dota 2 не отмечена в настройках продажи, поэтому гемы останутся лежать в инвентаре',
    notSelling: 'Продажа выключена, поэтому гемы останутся лежать в инвентаре',
  },
  {
    good: 'Worth buying',
    settings: 'Settings',
    notSold: 'Gems are not sold automatically',
    notTicked: 'Dota 2 is not ticked in the selling settings, so the gems will stay in the inventory',
    notSelling: 'Selling is off, so the gems will stay in the inventory',
  },
)

/** Общая рамка раздела: выключатель поиска, вкладки и то, без чего гемы не продадутся. */
export function CouriersFrame({ children }: { children: ReactNode }) {
  const t = useTexts()
  const names = useEngineNames()
  const hints = useEngineHints()
  const ask = useBuyingQuestion()
  const settings = useSettings().data
  const good = useCouriers({ q: '', is_all: false, page: 1 }).data
  const { switches, selling } = settings ?? {}
  const isSold = switches?.selling && selling?.games.includes(DOTA)

  return (
    <Page
      title={names.couriers}
      hint={hints.couriers}
      engine="couriers"
      beforeSwitch={async (isOn) => !isOn || !switches?.courier_buying || ask(true)}
      tabs={[
        { to: '/couriers', label: t.good, count: good?.count },
        { to: '/couriers/settings', label: t.settings },
      ]}
    >
      {switches && !isSold && (switches.couriers || Boolean(good?.bought.length)) && (
        <Note tone="warn" title={t.notSold} action={<SellButton games={[DOTA]} />}>
          {switches.selling ? t.notTicked : t.notSelling}
        </Note>
      )}
      {children}
    </Page>
  )
}
