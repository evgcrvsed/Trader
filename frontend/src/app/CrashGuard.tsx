import { RefreshCw, TriangleAlert } from 'lucide-react'
import { Component, useEffect, useRef, type ReactNode } from 'react'
import { useLocation } from 'react-router'

import { useStatus } from '@/api/queries'
import { defineTexts } from '@/i18n'
import { Button, Empty } from '@/ui'

const TRY_EVERY = 1000
const LAST_TRY = 'reloaded-at'
const ENOUGH = 20_000 // если только что уже открывали заново и не помогло, по кругу не ходим

const useTexts = defineTexts(
  {
    crashed: 'Страница сломалась',
    crashedHint: 'Бот при этом работает дальше. Обычно помогает обновить страницу',
    updated: 'Кабинет обновился',
    updatedHint: 'Открываю новую версию, это пара секунд',
    reload: 'Обновить',
  },
  {
    crashed: 'The page has crashed',
    crashedHint: 'The bot keeps working. Reloading the page usually helps',
    updated: 'The cabinet was updated',
    updatedHint: 'Opening the new version, it takes a couple of seconds',
    reload: 'Reload',
  },
)

/** Кабинет обновили, пока вкладка была открыта: она живёт старыми страницами, а недостающих на сервере уже нет. */
let isOutdated = false
window.addEventListener('vite:preloadError', () => {
  isOutdated = true
})

/** Открытую вкладку после обновления открываем заново, когда владелец переходит на другую страницу: так не пропадут несохранённые правки. */
export function useFreshVersion() {
  const version = useStatus().data?.version
  const { pathname } = useLocation()
  const opened = useRef({ version, pathname })
  useEffect(() => {
    const isMoved = opened.current.pathname !== pathname
    opened.current = { version: opened.current.version ?? version, pathname }
    if (!version || version === opened.current.version) return
    isOutdated = true
    if (isMoved) location.reload()
  }, [version, pathname])
}

/** Сломалась одна страница: меню и остальной кабинет продолжают работать. */
export class CrashGuard extends Component<{ children: ReactNode }, { isCrashed: boolean }> {
  override state = { isCrashed: false }

  static getDerivedStateFromError() {
    return { isCrashed: true }
  }

  override render() {
    return this.state.isCrashed ? <Crashed /> : this.props.children
  }
}

function Crashed() {
  const t = useTexts()
  const isReopening = isOutdated && Date.now() - Number(sessionStorage.getItem(LAST_TRY)) > ENOUGH
  useEffect(() => {
    if (!isReopening) return
    const timer = setInterval(async () => {
      const answer = await fetch('/api/session').catch(() => null) // пока контейнер перезапускается, не отвечает
      if (!answer?.ok) return
      sessionStorage.setItem(LAST_TRY, String(Date.now()))
      location.reload()
    }, TRY_EVERY)
    return () => clearInterval(timer)
  }, [isReopening])

  return (
    <Empty
      icon={isReopening ? RefreshCw : TriangleAlert}
      title={isReopening ? t.updated : t.crashed}
      action={
        <Button icon={RefreshCw} onClick={() => location.reload()}>
          {t.reload}
        </Button>
      }
    >
      {isReopening ? t.updatedHint : t.crashedHint}
    </Empty>
  )
}
