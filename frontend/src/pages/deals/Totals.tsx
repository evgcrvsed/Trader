import type { Deals } from '@/api/types'
import { defineTexts, useFormat } from '@/i18n'
import { Stat, Stats } from '@/ui'

import css from './Totals.module.css'

const useTexts = defineTexts(
  {
    month: 'Пришло за 30 дней',
    monthHint: 'комиссия Steam уже вычтена',
    profit: 'Заработано на перепродаже',
    profitHint: (date: string) => `с ${date}`,
    profitHelp: 'По вещам, которые куплены и уже проданы: сколько за них пришло минус сколько заплачено',
    expected: 'Ещё заработаешь',
    expectedHint: 'если купят то, на что есть спрос',
    doubtfulHint: (sum: string) => `и ещё ${sum}, если найдётся покупатель на вещи без спроса`,
    expectedHelp:
      'Сколько придёт за вещи на продаже минус сколько за них заплачено. Сюда же входит то, что купил бот и что Steam ещё неделю не даёт продать: его считаем по нынешней цене. Дорогое без спроса может стоять долго, поэтому оно отдельно',
    invested: 'Вложено в товар',
    investedHint: 'купленное для себя не считаем',
    investedHelp:
      'Сколько заплачено за то, что сейчас перепродаём: это купил бот, или оно уже стоит на продаже. Вещи, купленные для себя, сюда не входят, они в списке «Для себя»',
  },
  {
    month: 'Received in 30 days',
    monthHint: 'the Steam fee is already taken off',
    profit: 'Earned on resale',
    profitHint: (date: string) => `since ${date}`,
    profitHelp: 'For items that were bought and already sold: what came in for them minus what was paid',
    expected: 'Still to earn',
    expectedHint: 'if the items in demand are bought',
    doubtfulHint: (sum: string) => `and ${sum} more if somebody wants the items without demand`,
    expectedHelp:
      'What the items on sale will bring minus what was paid for them. It includes what the bot bought and Steam does not allow to sell for a week yet: that is counted at today’s price. Expensive items without demand may stay on sale for a long time, so they are counted separately',
    invested: 'Invested in goods',
    investedHint: 'what you bought for yourself is not counted',
    investedHelp:
      'What was paid for everything we resell now: the bot bought it, or it is already on sale. Items bought for yourself are not counted, they are in the “For myself” list',
  },
)

/** Главные числа страницы. Ещё не полученное приглушено, чтобы его не приняли за заработок. */
export function Totals({ deals }: { deals: Deals }) {
  const t = useTexts()
  const format = useFormat()
  return (
    <Stats>
      <Stat label={t.month} value={format.money(deals.month_income)} hint={t.monthHint} />
      <Stat
        label={t.profit}
        value={format.profit(deals.profit)}
        tone={deals.profit > 0 ? 'good' : deals.profit < 0 ? 'bad' : undefined}
        hint={deals.since && t.profitHint(format.fullDate(deals.since))}
        help={t.profitHelp}
      />
      <Stat label={t.expected} value={<span className={css.expected}>{format.profit(deals.expected_profit)}</span>} hint={deals.doubtful_profit > 0 ? t.doubtfulHint(format.profit(deals.doubtful_profit)) : t.expectedHint} help={t.expectedHelp} />
      <Stat label={t.invested} value={format.money(deals.invested)} hint={t.investedHint} help={t.investedHelp} />
    </Stats>
  )
}
