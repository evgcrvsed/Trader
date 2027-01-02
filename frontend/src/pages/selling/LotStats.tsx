import { Link } from 'react-router'

import { useLive, useSettings } from '@/api/queries'
import type { Lot } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Stat, Stats } from '@/ui'

import { countLots, sumIncome, sumPrice } from './lots'

const useTexts = defineTexts(
  {
    count: 'Лотов на продаже',
    checking: 'бот сейчас проверяет цены',
    soon: 'бот вот-вот проверит цены',
    next: (time: string) => `бот проверит цены в ${time}`,
    rests: (time: string) => `бот отдыхает до ${time}`,
    income: 'Придёт тебе',
    incomeHint: 'когда всё купят',
    incomeHelp: (price: string, fee: string) => `Покупатели заплатят ${price}, из них ${fee} заберут Steam и игры. Тут уже без этой комиссии.`,
    hot: 'Из них скоро',
    hotHint: (count: number) => `${ru.count(count, 'лот', 'лота', 'лотов')} с горячим спросом`,
    hotHelp: 'Горячий спрос: такой предмет покупают хотя бы раз в день, и твоя цена не выше обычной. Если продаж бот ещё не знает, он судит по заявкам на покупку. Остальное может стоять долго.',
    waiting: 'Ждут подтверждения',
    waitingHelp: 'Пока лот не подтверждён в Steam Guard, на маркете его не видно. Свои лоты бот подтверждает сам, обычно сразу.',
    confirm: 'Открыть подтверждения',
  },
  {
    count: 'Active listings',
    checking: 'the bot is checking prices now',
    soon: 'the bot is about to check prices',
    next: (time: string) => `the bot checks prices at ${time}`,
    rests: (time: string) => `the bot is resting until ${time}`,
    income: 'You will get',
    incomeHint: 'when everything sells',
    incomeHelp: (price: string, fee: string) => `Buyers will pay ${price}, and Steam and the games take ${fee} of it. This is the sum without that fee.`,
    hot: 'Likely soon',
    hotHint: (count: number) => `${en.count(count, 'listing', 'listings')} in hot demand`,
    hotHelp: 'Hot demand: such an item is bought at least once a day, and your price is not above the usual one. When the bot does not know the sales yet, it judges by the buy orders. The rest may stay on sale for a long time.',
    waiting: 'Need confirmation',
    waitingHelp: 'Until a listing is confirmed in Steam Guard, nobody sees it on the market. The bot confirms its own listings, usually at once.',
    confirm: 'Open confirmations',
  },
)

/** Когда бот снова сверит цены. Меняется чаще остальной страницы, поэтому живёт отдельно. */
function NextCheck() {
  const t = useTexts()
  const format = useFormat()
  const live = useLive().data
  const isOn = useSettings().data?.switches.selling
  if (!isOn || !live?.is_on) return null
  if (live.step?.until) return t.rests(format.time(live.step.until))
  if (live.step?.engine === 'selling') return t.checking
  if (!live.next_round) return null
  return Date.parse(live.next_round) < Date.now() ? t.soon : t.next(format.time(live.next_round))
}

/** Сколько стоит на продаже и сколько за это придёт. */
export function LotStats({ lots }: { lots: Lot[] }) {
  const t = useTexts()
  const format = useFormat()
  const income = sumIncome(lots)
  const hot = lots.filter((lot) => lot.demand === 'hot')
  const waiting = lots.reduce((sum, lot) => sum + lot.waiting, 0)

  return (
    <Stats>
      <Stat label={t.count} value={format.number(countLots(lots))} hint={<NextCheck />} />
      <Stat label={t.income} value={format.money(income)} hint={t.incomeHint} help={t.incomeHelp(format.money(sumPrice(lots)), format.money(sumPrice(lots) - income))} />
      <Stat label={t.hot} value={format.money(sumIncome(hot))} hint={t.hotHint(countLots(hot))} help={t.hotHelp} />
      {waiting > 0 && <Stat label={t.waiting} value={format.number(waiting)} hint={<Link to="/settings/confirmations">{t.confirm}</Link>} help={t.waitingHelp} />}
    </Stats>
  )
}
