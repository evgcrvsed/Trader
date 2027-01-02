import type { ReactNode } from 'react'

import { Page } from '@/app/Page'
import { defineTexts } from '@/i18n'

const useTexts = defineTexts(
  {
    title: 'Настройки',
    hint: 'Тут всё, что нужно боту для связи. Продажа, закупка и остальное настраиваются на своих страницах',
    account: 'Аккаунт Steam',
    confirmations: 'Подтверждения',
    proxies: 'Прокси',
    telegram: 'Telegram',
    advanced: 'Дополнительно',
  },
  {
    title: 'Settings',
    hint: 'Everything the bot needs to stay connected. Selling, buying and the rest are set up on their own pages',
    account: 'Steam account',
    confirmations: 'Confirmations',
    proxies: 'Proxies',
    telegram: 'Telegram',
    advanced: 'Advanced',
  },
)

/** Общая рамка страниц настроек: заголовок и вкладки. */
export function SettingsFrame({ children }: { children: ReactNode }) {
  const t = useTexts()
  return (
    <Page
      title={t.title}
      hint={t.hint}
      tabs={[
        { to: '/settings', label: t.account },
        { to: '/settings/confirmations', label: t.confirmations },
        { to: '/settings/proxies', label: t.proxies },
        { to: '/settings/telegram', label: t.telegram },
        { to: '/settings/advanced', label: t.advanced },
      ]}
    >
      {children}
    </Page>
  )
}
