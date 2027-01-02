import type { Lot } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Hint } from '@/ui'

import { Line } from './Line'
import css from './LotSums.module.css'

const USUAL_FEE = 14 // процентов от цены покупателя. Больше бывает только у дешёвых предметов

const useTexts = defineTexts(
  {
    price: 'Заплатит покупатель',
    fee: (percent: string) => `Заберут Steam и игра, ${percent}`,
    bigFee: 'Обычно это 13%. Но и Steam, и игра берут не меньше самой маленькой суммы на маркете, поэтому у дешёвых предметов комиссия заметнее.',
    income: 'Придёт тебе',
    together: (count: number) => `Вместе за ${ru.count(count, 'лот', 'лота', 'лотов')}`,
    bought: 'Куплено за',
    profit: 'Заработок, если купят',
  },
  {
    price: 'The buyer pays',
    fee: (percent: string) => `Steam and the game take ${percent}`,
    bigFee: 'Usually it is 13%. But both Steam and the game take at least the smallest sum on the market, so the fee on cheap items is higher.',
    income: 'You get',
    together: (count: number) => `Together for ${en.count(count, 'listing', 'listings')}`,
    bought: 'Bought for',
    profit: 'Profit if it sells',
  },
)

/** Из чего складывается то, что придёт за лот. */
export function LotSums({ lot }: { lot: Lot }) {
  const t = useTexts()
  const format = useFormat()
  const fee = lot.price - lot.income
  const percent = (fee / lot.price) * 100
  return (
    <dl className={css.sums}>
      <Line label={t.price}>{format.money(lot.price)}</Line>
      <Line
        label={
          <>
            {t.fee(format.percent(percent))} {percent > USUAL_FEE && <Hint>{t.bigFee}</Hint>}
          </>
        }
      >
        {format.money(-fee)}
      </Line>
      <Line label={t.income} className={css.total}>
        {format.money(lot.income)}
      </Line>
      {lot.count > 1 && <Line label={t.together(lot.count)}>{format.money(lot.income * lot.count)}</Line>}
      {lot.bought_for !== null && (
        <>
          <Line label={t.bought}>{format.money(-lot.bought_for)}</Line>
          <Line label={t.profit}>{format.profit(lot.income - lot.bought_for)}</Line>
        </>
      )}
    </dl>
  )
}
