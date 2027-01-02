import { Play, Power } from 'lucide-react'
import { useEffect, type ReactNode } from 'react'

import { useSettings, useStatus, useSwitch, useTradingSwitch } from '@/api/queries'
import { defineTexts } from '@/i18n'
import { Button, Note, Switch, Tabs, type Tab } from '@/ui'

import { EngineNow } from './EngineNow'
import { ENGINES, type TaskName } from './engines'
import css from './Page.module.css'

interface PageProps {
  title: string
  hint?: ReactNode // о чём страница, одной фразой
  engine?: TaskName // часть бота, которую тут включают
  beforeSwitch?: (isOn: boolean) => Promise<boolean> // переспросить перед тем, как включить или выключить
  hasOwnState?: boolean // что выключено или бот остановлен, страница говорит сама
  tabs?: Tab[]
  actions?: ReactNode
  children: ReactNode
}

const useTexts = defineTexts(
  {
    on: 'Включено',
    off: 'Выключено',
    offTitle: 'Сейчас выключено',
    turnOn: 'Включить',
    stopped: 'Бот остановлен, поэтому сейчас тут ничего не происходит',
    stoppedSelling: 'Бот остановлен: выставленные вещи продаются, но цены он не меняет и новое не выставляет',
    stoppedBuying: 'Бот остановлен, но заявки в Steam остаются, и по ним могут купить и без него',
    start: 'Запустить бота',
  },
  {
    on: 'On',
    off: 'Off',
    offTitle: 'Turned off now',
    turnOn: 'Turn on',
    stopped: 'The bot is stopped, so nothing is happening here now',
    stoppedSelling: 'The bot is stopped: listed items still sell, but it does not change prices or list anything new',
    stoppedBuying: 'The bot is stopped, but the orders stay in Steam and may buy without it',
    start: 'Start the bot',
  },
)

/** Каркас страницы: заголовок, выключатель части бота, вкладки и содержимое. */
export function Page({ title, hint, engine, beforeSwitch, hasOwnState, tabs, actions, children }: PageProps) {
  const t = useTexts()
  const status = useStatus().data
  const settings = useSettings().data
  const change = useSwitch()
  const trading = useTradingSwitch()
  const Icon = engine && ENGINES[engine].icon
  const isOn = engine && settings?.switches[engine]
  const isOffShown = engine && settings && !isOn && !hasOwnState
  const turn = async (next: boolean) => {
    if (engine && (!beforeSwitch || (await beforeSwitch(next)))) change.mutate({ name: engine, isOn: next })
  }

  useEffect(() => {
    document.title = `${title} · Trader`
  }, [title])

  return (
    <>
      <header className={css.header}>
        {Icon && (
          <span className={`${css.icon} ${isOn ? css.on : ''}`}>
            <Icon size={24} />
          </span>
        )}
        <div className={css.titles}>
          <h1>{title}</h1>
          {hint && !isOffShown && <p>{hint}</p>}
          {isOn && engine !== 'cards' && <EngineNow engine={engine} />}
        </div>
        <div className={css.actions}>
          {actions}
          {engine && settings && (
            <Switch
              label={isOn ? t.on : t.off}
              isOn={change.isPending ? change.variables.isOn : Boolean(isOn)}
              disabled={change.isPending}
              onChange={turn}
            />
          )}
        </div>
      </header>
      {tabs && <Tabs tabs={tabs} />}
      {isOffShown && (
        <Note
          title={t.offTitle}
          action={
            <Button look="main" size="small" icon={Power} isBusy={change.isPending} onClick={() => turn(true)}>
              {t.turnOn}
            </Button>
          }
        >
          {hint}
        </Note>
      )}
      {isOn && status?.account && !status.is_on && !hasOwnState && (
        <Note
          tone="warn"
          action={
            <Button look="main" size="small" icon={Play} isBusy={trading.isPending} onClick={() => trading.mutate({ account: status.account!.id, isOn: true })}>
              {t.start}
            </Button>
          }
        >
          {engine === 'selling' ? t.stoppedSelling : engine === 'buying' ? t.stoppedBuying : t.stopped}
        </Note>
      )}
      {children}
    </>
  )
}
