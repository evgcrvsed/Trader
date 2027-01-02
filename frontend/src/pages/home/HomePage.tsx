import { Globe, Play, Square, UserRound } from 'lucide-react'

import { useHome, useLive, useSettings, useStatus, useTradingSwitch } from '@/api/queries'
import { useEngineNames } from '@/app/engines'
import { Page } from '@/app/Page'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Button, Card, LinkButton, Skeleton, Stat, Stats, useConfirm } from '@/ui'

import { Attention } from './Attention'
import { GuardCode } from './GuardCode'
import css from './HomePage.module.css'
import { HourLanes } from './HourLanes'
import { LastDeals } from './LastDeals'
import { Scheme } from './Scheme'
import { Steps } from './Steps'

const useTexts = defineTexts(
  {
    title: 'Главная',
    works: 'Бот работает',
    worksHint: 'Вот чем он занят прямо сейчас. Нажми на любое дело, чтобы посмотреть или настроить его',
    starts: 'Бот запускается',
    startsHint: 'Вхожу в Steam, это до минуты',
    paused: (time: string) => `Пауза до ${time}`,
    pausedHint: (reason: string) => `${reason}. Потом бот продолжит сам`,
    checkLogin: 'Проверить вход',
    checkProxy: 'Проверить прокси',
    stopped: 'Бот остановлен',
    stoppedHint: (tasks: string) => (tasks ? `Когда запустишь, заработает: ${tasks}` : 'Всё выключено. Нажми на нужное дело на схеме и включи его'),
    start: 'Запустить бота',
    stop: 'Остановить',
    stopping: 'Останавливаю…',
    stopTitle: 'Остановить бота?',
    stopText: (count: number) =>
      `В Steam ${ru.count(count, 'стоит заявка', 'стоят заявки', 'стоит заявок')} на покупку. Они останутся, и по ним продолжат продавать тебе предметы.\n\nЧтобы их снять, сначала выключи закупку и подожди, пока бот всё уберёт.`,
    balance: 'На балансе',
    today: 'Пришло сегодня',
    month: 'Пришло за 30 дней',
    profit: 'Заработано на перепродаже',
    profitHelp: 'Сколько получено за проданное минус сколько за него заплачено. Комиссия Steam уже вычтена',
    byBot: (sum: string) => `закупкой бота: ${sum}`,
  },
  {
    title: 'Home',
    works: 'The bot is working',
    worksHint: 'This is what it is doing right now. Click any task to look at it or set it up',
    starts: 'The bot is starting',
    startsHint: 'Signing in to Steam, up to a minute',
    paused: (time: string) => `Paused until ${time}`,
    pausedHint: (reason: string) => `${reason}. Then the bot will go on by itself`,
    checkLogin: 'Check the sign-in',
    checkProxy: 'Check the proxies',
    stopped: 'The bot is stopped',
    stoppedHint: (tasks: string) => (tasks ? `When you start it, these will work: ${tasks}` : 'Everything is off. Click a task on the scheme and turn it on'),
    start: 'Start the bot',
    stop: 'Stop',
    stopping: 'Stopping…',
    stopTitle: 'Stop the bot?',
    stopText: (count: number) =>
      `${en.count(count, 'buy order is', 'buy orders are')} standing in Steam. They will stay, and people will go on selling to you.\n\nTo remove them, turn buying off first and wait until the bot has cleaned up.`,
    balance: 'Balance',
    today: 'Received today',
    month: 'Received in 30 days',
    profit: 'Earned on resale',
    profitHelp: 'What was received for the sold items minus what was paid for them. The Steam fee is already taken off',
    byBot: (sum: string) => `by the bot's buying: ${sum}`,
  },
)

/** Главная: работает ли бот, чем занят и сколько принёс. */
export function HomePage() {
  const t = useTexts()
  const format = useFormat()
  const confirm = useConfirm()
  const status = useStatus().data
  const live = useLive().data
  const home = useHome().data
  const settings = useSettings().data
  const trading = useTradingSwitch()
  const names = useEngineNames()
  const account = status?.account
  const isOn = status?.is_on ?? false
  const step = status?.step
  const isPaused = Boolean(step?.until && step.cause !== 'done')

  const enabled = settings ? (['selling', 'buying', 'parser', 'couriers', 'cards', 'bargains'] as const).filter((name) => settings.switches[name]) : []
  const [title, hint] = !status
    ? [t.title, undefined]
    : !isOn
      ? [t.stopped, t.stoppedHint(enabled.map((name) => names[name]).join(', '))]
      : isPaused
        ? [t.paused(format.time(step!.until!)), t.pausedHint(step!.text)]
        : !step || step.engine === 'bot'
          ? [t.starts, t.startsHint]
          : [t.works, t.worksHint]

  const toggle = async () => {
    if (isOn && home?.buying.standing && !(await confirm({ title: t.stopTitle, text: t.stopText(home.buying.standing), confirm: t.stop }))) return
    trading.mutate({ account: account!.id, isOn: !isOn })
  }

  return (
    <Page
      title={title}
      hint={hint}
      actions={
        account && (
          <>
            {isPaused && step?.cause === 'login' && (
              <LinkButton to="/settings" icon={UserRound}>
                {t.checkLogin}
              </LinkButton>
            )}
            {isPaused && step?.cause === 'proxy' && (
              <LinkButton to="/settings/proxies" icon={Globe}>
                {t.checkProxy}
              </LinkButton>
            )}
            <Button look={isOn ? 'plain' : 'main'} icon={isOn ? Square : Play} isBusy={trading.isPending} onClick={toggle}>
              {trading.isPending && isOn ? t.stopping : isOn ? t.stop : t.start}
            </Button>
          </>
        )
      }
    >
      {home && settings && <Attention home={home} settings={settings} />}
      <Card>{live && home && settings ? <Scheme /> : <Skeleton lines={8} />}</Card>
      {home && (
        <Stats>
          <Stat label={t.balance} value={account?.balance == null ? '—' : format.money(account.balance)} />
          <Stat label={t.today} value={format.money(home.money.today)} />
          <Stat label={t.month} value={format.money(home.money.month)} />
          <Stat label={t.profit} help={t.profitHelp} value={format.profit(home.money.profit)} tone={home.money.profit ? (home.money.profit > 0 ? 'good' : 'bad') : undefined} hint={t.byBot(format.profit(home.money.bought_profit))} />
        </Stats>
      )}
      <div className={css.columns}>
        <div>
          {live && live.shifts.length > 0 && <HourLanes shifts={live.shifts} />}
          {home && <LastDeals trades={home.events} />}
        </div>
        <div className={css.side}>
          {account && <GuardCode account={account.id} />}
          {live && <Steps steps={live.steps} />}
        </div>
      </div>
    </Page>
  )
}
