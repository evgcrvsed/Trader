import { CloudOff, RefreshCw, TriangleAlert } from 'lucide-react'
import { Component, useEffect, useRef, useState, type ReactNode } from 'react'

import { queryClient, useStatus } from '@/api/queries'
import { defineTexts } from '@/i18n'
import { Button, Empty, Skeleton } from '@/ui'

const TRY_EVERY = 1000
const LAST_TRY = 'reloaded-at'
const ENOUGH = 20_000 // если только что уже открывали заново и не помогло, по кругу не ходим
const TYPING = 'input:not([type=checkbox]), textarea, select'

const useTexts = defineTexts(
  {
    crashed: 'Страница сломалась',
    crashedHint: 'Бот при этом работает дальше. Обычно помогает обновить страницу',
    updated: 'Кабинет обновился',
    updatedHint: 'Открываю новую версию, это пара секунд',
    silent: 'Кабинет не отвечает',
    silentHint: 'Проверь, запущен ли Docker Desktop, и открой start.bat. Как только кабинет ответит, страница откроется сама',
    reload: 'Обновить',
  },
  {
    crashed: 'The page has crashed',
    crashedHint: 'The bot keeps working. Reloading the page usually helps',
    updated: 'The dashboard was updated',
    updatedHint: 'Opening the new version, it takes a couple of seconds',
    silent: 'The dashboard is not answering',
    silentHint: 'Check that Docker Desktop is running and open start.bat. As soon as the dashboard answers, the page will open by itself',
    reload: 'Reload',
  },
)

/** Кусок кабинета не загрузился: или его обновили, пока вкладка была открыта, и старых файлов на сервере уже нет, или сервер молчит. */
let isOutdated = false
window.addEventListener('vite:preloadError', () => {
  isOutdated = true
})

/** Владелец что-то вписывает, решает или ждёт ответа на кнопку. Открыть страницу заново значит всё это потерять. */
const isBusy = () =>
  document.querySelector('[data-save-bar], dialog[open]') !== null || Boolean(document.activeElement?.matches(TYPING)) || queryClient.isMutating() > 0

/** Кабинет обновили, пока вкладка была открыта: открываем её заново сразу или как только владелец закончит начатое. */
export function useFreshVersion() {
  const version = useStatus().data?.version
  const opened = useRef(version)
  useEffect(() => {
    opened.current ??= version
    if (!version || version === opened.current) return
    isOutdated = true
    const reopen = () => isBusy() || location.reload()
    reopen()
    const timer = setInterval(reopen, TRY_EVERY)
    return () => clearInterval(timer)
  }, [version])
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
  const [isReopening] = useState(() => isOutdated && Date.now() - Number(sessionStorage.getItem(LAST_TRY)) > ENOUGH)
  return isReopening ? <Reopening /> : <Broken />
}

function Broken() {
  const t = useTexts()
  return (
    <Empty
      icon={TriangleAlert}
      title={t.crashed}
      action={
        <Button icon={RefreshCw} onClick={() => location.reload()}>
          {t.reload}
        </Button>
      }
    >
      {t.crashedHint}
    </Empty>
  )
}

/** Открывает страницу заново, как только кабинет ответит. Пока контейнер перезапускается или остановлен, он молчит. */
function Reopening() {
  const t = useTexts()
  const [isAnswering, setIsAnswering] = useState<boolean>() // пока не спросили, не знаем, что случилось
  useEffect(() => {
    const ask = async () => {
      const answer = await fetch('/api/session').catch(() => null)
      setIsAnswering(Boolean(answer?.ok))
      if (!answer?.ok) return
      sessionStorage.setItem(LAST_TRY, String(Date.now()))
      location.reload()
    }
    ask()
    const timer = setInterval(ask, TRY_EVERY)
    return () => clearInterval(timer)
  }, [])

  if (isAnswering === undefined) return <Skeleton lines={6} />
  return (
    <Empty icon={isAnswering ? RefreshCw : CloudOff} title={isAnswering ? t.updated : t.silent}>
      {isAnswering ? t.updatedHint : t.silentHint}
    </Empty>
  )
}
