import { Play } from 'lucide-react'

import { useSettings, useStatus, useTradingSwitch } from '@/api/queries'
import type { Orders } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Button, LinkButton, Note } from '@/ui'

import { useClearing } from './useClearing'

const useTexts = defineTexts(
  {
    clearing: (count: number) => `Бот снимает заявки, ${ru.plural(count, { one: 'осталась', other: 'осталось' })} ${ru.number(count)}`,
    clearingText: (time: string) => `Это ещё около ${time}. Пока они стоят, покупки по ним возможны`,
    left: (count: number) => `В Steam ${ru.plural(count, { one: 'осталась', other: 'осталось' })} ${ru.count(count, 'заявка', 'заявки', 'заявок')}`,
    leftText: 'Бот остановлен, поэтому они не снимутся, и покупки по ним возможны',
    start: 'Запустить и снять',
    full: 'Новых заявок бот пока не ставит',
    fullText: (sum: string, limit: string) => `В непроданном уже ${sum}, а предел ${limit}. Продолжит, когда что-нибудь продаст`,
    limit: 'Изменить предел',
    notSold: (games: string) => `Купленное в ${games} само не продаётся`,
    notSoldText: 'Этих игр нет в настройках продажи, поэтому предметы останутся лежать в инвентаре',
    nothingSold: 'Купленное само не продаётся',
    nothingSoldText: 'Продажа выключена, поэтому предметы останутся лежать в инвентаре',
    toSelling: 'Настроить продажу',
  },
  {
    clearing: (count: number) => `The bot is cancelling orders, ${en.number(count)} left`,
    clearingText: (time: string) => `It takes about ${time} more. While they stand, they may still buy something`,
    left: (count: number) => `${en.count(count, 'order is', 'orders are')} left in Steam`,
    leftText: 'The bot is stopped, so they will not be cancelled and may still buy something',
    start: 'Start and cancel them',
    full: 'The bot places no new orders for now',
    fullText: (sum: string, limit: string) => `${sum} is already in unsold goods, and the limit is ${limit}. It will continue when something is sold`,
    limit: 'Change the limit',
    notSold: (games: string) => `Purchases in ${games} are not sold automatically`,
    notSoldText: 'These games are not in the selling settings, so the items will stay in the inventory',
    nothingSold: 'Purchases are not sold automatically',
    nothingSoldText: 'Selling is off, so the items will stay in the inventory',
    toSelling: 'Set up selling',
  },
)

/** То, без чего закупка работает не так, как ждёшь. Когда всё хорошо, ничего не показывает. */
export function Warnings({ orders }: { orders: Orders }) {
  const t = useTexts()
  const format = useFormat()
  const settings = useSettings().data
  const status = useStatus().data
  const trading = useTradingSwitch()
  const time = useClearing(orders.standing)
  if (!settings || !status?.account || !time) return null

  const { account, is_on: isRunning } = status
  const isOn = settings.switches.buying
  const limit = settings.buying.max_unsold
  return (
    <>
      {!isOn && orders.standing > 0 && (
        <Note
          tone="warn"
          title={isRunning ? t.clearing(orders.standing) : t.left(orders.standing)}
          action={
            !isRunning && (
              <Button look="main" size="small" icon={Play} isBusy={trading.isPending} onClick={() => trading.mutate({ account: account.id, isOn: true })}>
                {t.start}
              </Button>
            )
          }
        >
          {isRunning ? t.clearingText(time) : t.leftText}
        </Note>
      )}
      {isOn && orders.unsold >= limit && (
        <Note
          tone="warn"
          title={t.full}
          action={
            <LinkButton to="/buying/settings" size="small">
              {t.limit}
            </LinkButton>
          }
        >
          {t.fullText(format.bigMoney(orders.unsold), format.bigMoney(limit))}
        </Note>
      )}
      {(isOn || orders.unsold > 0) && orders.not_sold.length > 0 && (
        <Note
          tone="warn"
          title={settings.switches.selling ? t.notSold(orders.not_sold.join(', ')) : t.nothingSold}
          action={
            <LinkButton to="/selling/settings" size="small">
              {t.toSelling}
            </LinkButton>
          }
        >
          {settings.switches.selling ? t.notSoldText : t.nothingSoldText}
        </Note>
      )}
    </>
  )
}
