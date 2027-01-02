import { useQueryClient } from '@tanstack/react-query'
import { CloudOff, RefreshCw } from 'lucide-react'
import { lazy, Suspense, useEffect } from 'react'
import { Navigate, Route, Routes } from 'react-router'

import { ApiError } from '@/api/client'
import { useAccounts, useSession } from '@/api/queries'
import type { Session } from '@/api/types'
import { defineTexts, useLanguage } from '@/i18n'
import { LoginPage } from '@/pages/login/LoginPage'
import { Button, Empty } from '@/ui'

import { Layout } from './Layout'
import css from './Layout.module.css'

const useTexts = defineTexts(
  {
    silent: 'Кабинет не отвечает',
    silentHint: 'Как только сможет, он откроется сам. Если это надолго, проверь, запущен ли Docker Desktop, и открой start.bat',
    retry: 'Повторить',
  },
  {
    silent: 'The dashboard is not answering',
    silentHint: 'It will open by itself as soon as it can. If that takes long, check that Docker Desktop is running and open start.bat',
    retry: 'Try again',
  },
)

const page = <Name extends string>(load: () => Promise<Record<Name, React.ComponentType>>, name: Name) =>
  lazy(async () => ({ default: (await load())[name] }))

const HomePage = page(() => import('@/pages/home/HomePage'), 'HomePage')
const WelcomePage = page(() => import('@/pages/welcome/WelcomePage'), 'WelcomePage')
const LotsPage = page(() => import('@/pages/selling/LotsPage'), 'LotsPage')
const SkippedPage = page(() => import('@/pages/selling/SkippedPage'), 'SkippedPage')
const SellingSettingsPage = page(() => import('@/pages/selling/SellingSettingsPage'), 'SellingSettingsPage')
const OrdersPage = page(() => import('@/pages/buying/OrdersPage'), 'OrdersPage')
const WaitingPage = page(() => import('@/pages/buying/WaitingPage'), 'WaitingPage')
const BuyingSettingsPage = page(() => import('@/pages/buying/BuyingSettingsPage'), 'BuyingSettingsPage')
const DealsPage = page(() => import('@/pages/deals/DealsPage'), 'DealsPage')
const FindsPage = page(() => import('@/pages/finds/FindsPage'), 'FindsPage')
const FindsSettingsPage = page(() => import('@/pages/finds/FindsSettingsPage'), 'FindsSettingsPage')
const CouriersPage = page(() => import('@/pages/couriers/CouriersPage'), 'CouriersPage')
const CouriersSettingsPage = page(() => import('@/pages/couriers/CouriersSettingsPage'), 'CouriersSettingsPage')
const CardsPage = page(() => import('@/pages/cards/CardsPage'), 'CardsPage')
const BargainsPage = page(() => import('@/pages/bargains/BargainsPage'), 'BargainsPage')
const BoughtPage = page(() => import('@/pages/bargains/BoughtPage'), 'BoughtPage')
const BargainsSettingsPage = page(() => import('@/pages/bargains/BargainsSettingsPage'), 'BargainsSettingsPage')
const JournalPage = page(() => import('@/pages/journal/JournalPage'), 'JournalPage')
const AccountPage = page(() => import('@/pages/settings/AccountPage'), 'AccountPage')
const ProxiesPage = page(() => import('@/pages/settings/ProxiesPage'), 'ProxiesPage')
const TelegramPage = page(() => import('@/pages/settings/TelegramPage'), 'TelegramPage')
const AdvancedPage = page(() => import('@/pages/settings/AdvancedPage'), 'AdvancedPage')
const ConfirmationsPage = page(() => import('@/pages/settings/ConfirmationsPage'), 'ConfirmationsPage')

/** Пускает в кабинет только вошедшего, а того, у кого ещё нет аккаунта, сразу ведёт его добавить. */
export function App() {
  const session = useSession()
  const { setLanguage } = useLanguage()
  useSignOutOnExpiry()

  const { is_owner: isOwner, language } = session.data ?? {}
  useEffect(() => {
    if (isOwner && language) setLanguage(language)
  }, [isOwner, language, setLanguage])

  if (!session.data) return session.errorUpdateCount > 0 ? <Silent /> : null // заставка ещё на экране
  if (!isOwner) return <LoginPage session={session.data} />
  return <Cabinet />
}

/** Кабинет не смог ответить, например база ещё поднимается. Спрашиваем снова сами, но и ждать молча не заставляем. */
function Silent() {
  const t = useTexts()
  const session = useSession()
  return (
    <main className={css.alone}>
      <Empty
        icon={CloudOff}
        title={t.silent}
        action={
          <Button icon={RefreshCw} isBusy={session.isFetching} onClick={() => session.refetch()}>
            {t.retry}
          </Button>
        }
      >
        {t.silentHint}
      </Empty>
    </main>
  )
}

function Cabinet() {
  const accounts = useAccounts()
  if (!accounts.data && accounts.errorUpdateCount === 0) return null // не isError: на время новой попытки он сбрасывается, и кабинет бы моргал
  return (
    <Routes>
      <Route
        path="add-account"
        element={
          <Suspense>
            <WelcomePage />
          </Suspense>
        }
      />
      <Route element={accounts.data?.length === 0 ? <Navigate to="/add-account" replace /> : <Layout />}>
        <Route index element={<HomePage />} />
        <Route path="selling" element={<LotsPage />} />
        <Route path="selling/skipped" element={<SkippedPage />} />
        <Route path="selling/settings" element={<SellingSettingsPage />} />
        <Route path="buying" element={<OrdersPage />} />
        <Route path="buying/waiting" element={<WaitingPage />} />
        <Route path="buying/settings" element={<BuyingSettingsPage />} />
        <Route path="deals" element={<DealsPage />} />
        <Route path="finds" element={<FindsPage />} />
        <Route path="finds/settings" element={<FindsSettingsPage />} />
        <Route path="couriers" element={<CouriersPage />} />
        <Route path="couriers/settings" element={<CouriersSettingsPage />} />
        <Route path="cards" element={<CardsPage />} />
        <Route path="bargains" element={<BargainsPage />} />
        <Route path="bargains/bought" element={<BoughtPage />} />
        <Route path="bargains/settings" element={<BargainsSettingsPage />} />
        <Route path="journal" element={<JournalPage />} />
        <Route path="settings" element={<AccountPage />} />
        <Route path="settings/confirmations" element={<ConfirmationsPage />} />
        <Route path="settings/proxies" element={<ProxiesPage />} />
        <Route path="settings/telegram" element={<TelegramPage />} />
        <Route path="settings/advanced" element={<AdvancedPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}

/** Если вход в кабинет закончился, любой запрос вернёт 401: показываем форму входа. */
function useSignOutOnExpiry() {
  const client = useQueryClient()
  useEffect(
    () =>
      client.getQueryCache().subscribe(({ query }) => {
        const error = query.state.error
        const session = client.getQueryData<Session>(['session'])
        if (error instanceof ApiError && error.status === 401 && session?.is_owner) client.setQueryData(['session'], { ...session, is_owner: false })
      }),
    [client],
  )
}
