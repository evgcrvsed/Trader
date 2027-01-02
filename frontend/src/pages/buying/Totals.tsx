import { useSettings } from '@/api/queries'
import type { Orders } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Stat, Stats } from '@/ui'

const useTexts = defineTexts(
  {
    standing: 'В заявках',
    standingHelp: 'Эти деньги ещё на балансе. Steam спишет их, когда кто-то продаст предмет по заявке',
    allowed: (sum: string) => `Steam разрешает до ${sum}`,
    bought: 'Куплено ботом',
    boughtHelp: 'Сколько предметов пришло по этим заявкам. Новые покупки бот находит в истории сделок Steam, её он читает раз в полчаса',
    sold: (count: number) => `из них продано ${ru.number(count)}`,
    unsold: 'В непроданном',
    unsoldHelp: 'Сколько заплачено за предметы, которые бот купил и ещё не продал. То, что ты покупаешь себе, сюда не входит',
    limit: (sum: string) => `предел ${sum}`,
    earned: 'Заработано',
    earnedHelp: 'Сколько получено за проданное минус сколько за него заплачено. Комиссия Steam уже вычтена',
  },
  {
    standing: 'In orders',
    standingHelp: 'This money is still on the balance. Steam takes it when somebody sells an item to an order',
    allowed: (sum: string) => `Steam allows up to ${sum}`,
    bought: 'Bought by the bot',
    boughtHelp: 'How many items these orders have brought. The bot finds new purchases in the Steam history, which it reads every half an hour',
    sold: (count: number) => `${en.number(count)} of them sold`,
    unsold: 'In unsold goods',
    unsoldHelp: 'What was paid for the items the bot bought and has not sold yet. What you buy for yourself is not counted',
    limit: (sum: string) => `the limit is ${sum}`,
    earned: 'Earned',
    earnedHelp: 'What was received for the sold items minus what was paid for them. The Steam fee is already taken off',
  },
)

/** Сколько денег в заявках и что они уже принесли. */
export function Totals({ orders }: { orders: Orders }) {
  const t = useTexts()
  const format = useFormat()
  const settings = useSettings().data
  return (
    <Stats>
      <Stat
        label={t.standing}
        help={t.standingHelp}
        value={format.bigMoney(orders.standing_total)}
        hint={orders.allowed !== null && t.allowed(format.bigMoney(orders.allowed))}
      />
      <Stat label={t.bought} help={t.boughtHelp} value={format.number(orders.bought)} hint={t.sold(orders.sold)} />
      <Stat label={t.unsold} help={t.unsoldHelp} value={format.money(orders.unsold)} hint={settings && t.limit(format.bigMoney(settings.buying.max_unsold))} />
      <Stat
        label={t.earned}
        help={t.earnedHelp}
        value={format.profit(orders.profit)}
        tone={orders.profit > 0 ? 'good' : orders.profit < 0 ? 'bad' : undefined}
      />
    </Stats>
  )
}
