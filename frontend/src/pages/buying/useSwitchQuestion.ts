import { useAccounts, useSettings, useStatus } from '@/api/queries'
import type { Orders } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { useConfirm } from '@/ui'

import { useClearing } from './useClearing'

const useTexts = defineTexts(
  {
    onTitle: 'Включить закупку?',
    onText: (sum: string, limit: string, balance: string) =>
      `Бот поставит заявки на сумму ${sum}. Когда кто-то продаст тебе предмет по твоей цене, деньги спишутся сами.\n\nЕсли в непроданном накопится ${limit}, новых заявок бот не поставит, но старые останутся. В худшем случае может уйти весь баланс${balance}.`,
    upTo: (sum: string) => `до ${sum}`,
    anySum: 'до десяти балансов, больше Steam не разрешает',
    now: (sum: string) => `, сейчас это ${sum}`,
    on: 'Включить закупку',
    offTitle: 'Выключить закупку?',
    offText: (count: number, time: string) =>
      `Бот снимет ${ru.count(count, 'заявку', 'заявки', 'заявок')}, это около ${time}. Пока они стоят, покупки по ним ещё возможны.\n\nВключишь снова, и ставить их придётся заново.`,
    offStopped: (count: number) =>
      `В Steam ${ru.count(count, 'стоит заявка', 'стоят заявки', 'стоит заявок')}. Бот остановлен, поэтому снимет их, только когда ты его запустишь. До этого покупки по ним возможны.`,
    off: 'Выключить закупку',
  },
  {
    onTitle: 'Turn buying on?',
    onText: (sum: string, limit: string, balance: string) =>
      `The bot will place orders worth ${sum}. When somebody sells you an item at your price, the money is taken automatically.\n\nWhen ${limit} is stuck in unsold goods, the bot places no new orders, but the old ones stay. In the worst case you may spend the whole balance${balance}.`,
    upTo: (sum: string) => `up to ${sum}`,
    anySum: 'up to ten balances, Steam does not allow more',
    now: (sum: string) => `, now it is ${sum}`,
    on: 'Turn buying on',
    offTitle: 'Turn buying off?',
    offText: (count: number, time: string) =>
      `The bot will cancel ${en.count(count, 'order', 'orders')}, it takes about ${time}. While they stand, they may still buy something.\n\nIf you turn it on again, they will have to be placed anew.`,
    offStopped: (count: number) =>
      `${en.count(count, 'order is', 'orders are')} standing in Steam. The bot is stopped, so it will cancel them only when you start it. Until then they may buy something.`,
    off: 'Turn buying off',
  },
)

/** Спрашивает перед выключателем: заявки тратят деньги сами, а снимать их долго. */
export function useSwitchQuestion(orders: Orders | undefined) {
  const t = useTexts()
  const format = useFormat()
  const confirm = useConfirm()
  const settings = useSettings().data
  const status = useStatus().data
  const accounts = useAccounts().data
  // Пока список заявок грузится, их число подскажет аккаунт
  const standing = orders?.standing ?? accounts?.reduce((sum, account) => sum + account.standing_orders, 0) ?? 0
  const time = useClearing(standing)

  return async (isOn: boolean) => {
    if (!settings || !time) return false
    if (!isOn) {
      return standing === 0 || confirm({ title: t.offTitle, text: status?.is_on ? t.offText(standing, time) : t.offStopped(standing), confirm: t.off })
    }
    const balance = status?.account?.balance
    return confirm({
      title: t.onTitle,
      text: t.onText(
        orders?.allowed ? t.upTo(format.bigMoney(orders.allowed)) : t.anySum,
        format.bigMoney(settings.buying.max_unsold),
        balance == null ? '' : t.now(format.money(balance)),
      ),
      confirm: t.on,
    })
  }
}
