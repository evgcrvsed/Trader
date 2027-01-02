import { Gem, ScrollText, ShieldCheck, ShoppingCart, Tag, X } from 'lucide-react'

import { useSaveSettings, useStatus, useSwitch, useTradingSwitch } from '@/api/queries'
import type { Home, Settings } from '@/api/types'
import { useEngineNames } from '@/app/engines'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Button, LinkButton, Note, useConfirm, useToast } from '@/ui'

const STEAM = '753' // карточки — предметы самого Steam

const useTexts = defineTexts(
  {
    notSold: (games: string) => `Купленное в ${games} бот не продаёт: этих игр нет в настройках продажи`,
    sell: 'Продавать',
    cardsNotSold: 'Карточки выпадают, но не продаются',
    sellCards: 'Продавать карточки',
    sells: 'Готово, бот начнёт это продавать',
    gems: (count: number) => `Пора вынуть гемы: ${ru.count(count, 'купленный курьер ждёт', 'купленных курьера ждут', 'купленных курьеров ждут')}`,
    toCouriers: 'К курьерам',
    waiting: (count: number) => `${ru.count(count, 'лот ждёт', 'лота ждут', 'лотов ждут')} подтверждения в Steam Guard`,
    confirm: 'Посмотреть',
    full: (sum: string) => `Новых заявок бот не ставит: в непроданном уже ${sum}`,
    toBuying: 'Изменить предел',
    standing: (sum: string) => `Бот остановлен, но в Steam стоят заявки на ${sum}. По ним купят и без него`,
    clear: 'Снять заявки',
    clearTitle: 'Снять все заявки?',
    clearText: (count: number, hours: string) =>
      `Бот запустится, выключит закупку и снимет ${ru.count(count, 'заявку', 'заявки', 'заявок')}. Это около ${hours}. Заработают и другие включённые дела.`,
    clearConfirm: 'Запустить и снять',
    problem: (part: string, time: string) => `${part}, ${time}`,
    log: 'В журнал',
  },
  {
    notSold: (games: string) => `The bot does not sell what is bought in ${games}: these games are not in the selling settings`,
    sell: 'Sell it',
    cardsNotSold: 'Cards drop but do not sell',
    sellCards: 'Sell cards',
    sells: 'Done, the bot will start selling it',
    gems: (count: number) => `Time to extract the gems: ${en.count(count, 'bought courier is', 'bought couriers are')} waiting`,
    toCouriers: 'To the couriers',
    waiting: (count: number) => `${en.count(count, 'listing is', 'listings are')} waiting for Steam Guard`,
    confirm: 'Have a look',
    full: (sum: string) => `The bot places no new orders: ${sum} is already in unsold goods`,
    toBuying: 'Change the limit',
    standing: (sum: string) => `The bot is stopped, but orders worth ${sum} stand in Steam. They buy without it`,
    clear: 'Cancel the orders',
    clearTitle: 'Cancel all orders?',
    clearText: (count: number, hours: string) =>
      `The bot will start, turn buying off and cancel ${en.count(count, 'order', 'orders')}. It takes about ${hours}. The other tasks that are on will work too.`,
    clearConfirm: 'Start and cancel',
    problem: (part: string, time: string) => `${part}, ${time}`,
    log: 'To the log',
  },
)

/** То, с чем бот сам не справится, и кнопка, которая это решает. Когда всё хорошо, ничего не показывает. */
export function Attention({ home, settings }: { home: Home; settings: Settings }) {
  const t = useTexts()
  const names = useEngineNames()
  const format = useFormat()
  const toast = useToast()
  const confirm = useConfirm()
  const status = useStatus().data
  const save = useSaveSettings('selling')
  const change = useSwitch()
  const trading = useTradingSwitch()

  const { selling, buying, cards, couriers } = home
  const sold = settings.switches.selling ? settings.selling.games : []
  const notSold = settings.games.filter((game) => settings.buying.games.includes(game.app_id) && !sold.includes(game.app_id))
  const sell = async (games: string[]) => {
    try {
      await save.mutateAsync({ ...settings.selling, games: [...new Set([...settings.selling.games, ...games])] })
      if (!settings.switches.selling) await change.mutateAsync({ name: 'selling', isOn: true })
      toast.show(t.sells)
    } catch (error) {
      toast.showError(error as Error)
    }
  }
  const clearOrders = async () => {
    const hours = format.duration((buying.standing / settings.general.requests_per_minute) * 60_000)
    if (!(await confirm({ title: t.clearTitle, text: t.clearText(buying.standing, hours), confirm: t.clearConfirm }))) return
    await change.mutateAsync({ name: 'buying', isOn: false })
    trading.mutate({ account: status!.account!.id, isOn: true })
  }

  return (
    <>
      {status?.account && !status.is_on && buying.standing > 0 && (
        <Note tone="warn" action={<Button size="small" icon={X} isBusy={change.isPending || trading.isPending} onClick={clearOrders}>{t.clear}</Button>}>
          {t.standing(format.bigMoney(buying.total))}
        </Note>
      )}
      {settings.switches.buying && notSold.length > 0 && (
        <Note tone="warn" action={<Button size="small" icon={Tag} isBusy={save.isPending} onClick={() => sell(notSold.map((game) => game.app_id))}>{t.sell}</Button>}>
          {t.notSold(notSold.map((game) => game.title).join(', '))}
        </Note>
      )}
      {settings.switches.cards && cards.left > 0 && !sold.includes(STEAM) && (
        <Note tone="warn" action={<Button size="small" icon={Tag} isBusy={save.isPending} onClick={() => sell([STEAM])}>{t.sellCards}</Button>}>
          {t.cardsNotSold}
        </Note>
      )}
      {settings.switches.buying && buying.unsold >= settings.buying.max_unsold && (
        <Note tone="warn" action={<LinkButton to="/buying/settings" size="small" icon={ShoppingCart}>{t.toBuying}</LinkButton>}>
          {t.full(format.bigMoney(buying.unsold))}
        </Note>
      )}
      {selling.waiting > 0 && (
        <Note tone="warn" action={<LinkButton to="/settings/confirmations" size="small" icon={ShieldCheck}>{t.confirm}</LinkButton>}>
          {t.waiting(selling.waiting)}
        </Note>
      )}
      {couriers.bought > 0 && (
        <Note action={<LinkButton to="/couriers" size="small" icon={Gem}>{t.toCouriers}</LinkButton>}>{t.gems(couriers.bought)}</Note>
      )}
      {home.problems.slice(0, 1).map((problem) => (
        <Note
          key={problem.time}
          tone="bad"
          title={t.problem(problem.engine ? names[problem.engine] : problem.source, problem.time.slice(0, 5))}
          action={<LinkButton to="/journal?show=problems" size="small" icon={ScrollText}>{t.log}</LinkButton>}
        >
          {problem.text}
        </Note>
      ))}
    </>
  )
}
