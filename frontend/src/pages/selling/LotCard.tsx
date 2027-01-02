import { ExternalLink, Hourglass, Info } from 'lucide-react'

import type { Lot } from '@/api/types'
import { defineTexts, useFormat } from '@/i18n'
import { DemandBadge, ItemImage } from '@/ui'

import { Line } from './Line'
import css from './LotCard.module.css'
import { describe } from './lots'

const useTexts = defineTexts(
  {
    market: (title: string) => `Открыть на маркете: ${title}`,
    waiting: 'ждёт подтверждения',
    income: (sum: string) => `придёт ${sum}`,
    demand: 'Спрос',
    bought: 'Куплено за',
    profit: 'Заработок',
  },
  {
    market: (title: string) => `Open on the market: ${title}`,
    waiting: 'needs confirmation',
    income: (sum: string) => `you get ${sum}`,
    demand: 'Demand',
    bought: 'Bought for',
    profit: 'Profit',
  },
)

/** Предмет на продаже. Картинка ведёт на маркет, остальная карточка открывает подробности. */
export function LotCard({ lot, onOpen }: { lot: Lot; onOpen: () => void }) {
  const t = useTexts()
  const format = useFormat()
  return (
    <li className={css.card}>
      <a className={css.picture} href={lot.item.url} target="_blank" rel="noreferrer" aria-label={t.market(lot.item.title)}>
        <ItemImage icon={lot.item.icon} size={148} />
        {lot.count > 1 && <span className={css.count}>×{lot.count}</span>}
        <span className={css.out}>
          <ExternalLink size={14} />
        </span>
        {lot.waiting > 0 && (
          <span className={css.waiting}>
            <Hourglass size={13} />
            {t.waiting}
          </span>
        )}
      </a>
      <div className={css.title}>
        <h3>
          <button type="button" onClick={onOpen}>
            {lot.item.title}
          </button>
        </h3>
        <p>{describe(lot.item)}</p>
      </div>
      <div className={css.price}>
        <strong>{format.money(lot.price)}</strong>
        <Info size={16} />
        <span>{t.income(format.money(lot.income))}</span>
      </div>
      <dl className={css.facts}>
        <Line label={t.demand}>
          <DemandBadge demand={lot.demand} />
        </Line>
        {lot.bought_for !== null && (
          <>
            <Line label={t.bought}>{format.money(lot.bought_for)}</Line>
            <Line label={t.profit}>{format.profit(lot.income - lot.bought_for)}</Line>
          </>
        )}
      </dl>
    </li>
  )
}
