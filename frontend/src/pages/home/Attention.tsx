import { Gem, ShieldCheck, ShoppingCart, X } from 'lucide-react'

import { useStatus, useSwitch, useTradingSwitch } from '@/api/queries'
import type { Home, Settings } from '@/api/types'
import { STEAM } from '@/app/engines'
import { SellButton } from '@/app/SellButton'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Button, LinkButton, Note, useConfirm } from '@/ui'

import { Problem } from './Problem'

const useTexts = defineTexts(
  {
    off: (things: string) => `Продажа выключена, поэтому бот не продаёт ${things}`,
    bought: 'купленное',
    cards: 'выпавшие карточки',
    both: 'ни купленное, ни выпавшие карточки',
    notSold: (games: string) => `Купленное в ${games} бот не продаёт: этих игр нет в настройках продажи`,
    cardsNotSold: 'Карточки выпадают, но не продаются: Steam не отмечен в настройках продажи',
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
  },
  {
    off: (things: string) => `Selling is off, so the bot does not sell ${things}`,
    bought: 'what it has bought',
    cards: 'the cards that drop',
    both: 'what it has bought or the cards that drop',
    notSold: (games: string) => `The bot does not sell what is bought in ${games}: these games are not in the selling settings`,
    cardsNotSold: 'Cards drop but do not sell: Steam is not ticked in the selling settings',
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
  },
)

/** То, с чем бот сам не справится, и кнопка, которая это решает. Когда всё хорошо, ничего не показывает. */
export function Attention({ home, settings }: { home: Home; settings: Settings }) {
  const t = useTexts()
  const format = useFormat()
  const confirm = useConfirm()
  const status = useStatus().data
  const change = useSwitch()
  const trading = useTradingSwitch()

  const { selling, buying, cards, couriers } = home
  const { switches } = settings
  const isSold = (game: string) => settings.selling.games.includes(game)
  const notSold = settings.games.filter((game) => switches.buying && settings.buying.games.includes(game.app_id) && !isSold(game.app_id))
  const hasCards = switches.cards && cards.left > 0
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
      {!switches.selling && (switches.buying || hasCards) && (
        <Note tone="warn" action={<SellButton />}>
          {t.off(!hasCards ? t.bought : switches.buying ? t.both : t.cards)}
        </Note>
      )}
      {switches.selling && notSold.length > 0 && (
        <Note tone="warn" action={<SellButton games={notSold.map((game) => game.app_id)} />}>
          {t.notSold(notSold.map((game) => game.title).join(', '))}
        </Note>
      )}
      {switches.selling && hasCards && !isSold(STEAM) && (
        <Note tone="warn" action={<SellButton games={[STEAM]} />}>{t.cardsNotSold}</Note>
      )}
      {switches.buying && buying.unsold >= settings.buying.max_unsold && (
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
      {home.problems[0] && <Problem problem={home.problems[0]} />}
    </>
  )
}
