import { ArrowRight, Receipt } from 'lucide-react'

import type { Trade } from '@/api/types'
import { defineTexts, useFormat } from '@/i18n'
import { Card, Empty, ItemCell, LinkButton } from '@/ui'

import css from './LastDeals.module.css'

const useTexts = defineTexts(
  {
    title: 'Последние сделки',
    all: 'Все сделки',
    sold: (time: string) => `Продано, ${time}`,
    bought: (time: string) => `Куплено, ${time}`,
    empty: 'Сделок пока нет',
    hint: 'Появятся, когда что-нибудь купят',
  },
  {
    title: 'Latest deals',
    all: 'All deals',
    sold: (time: string) => `Sold, ${time}`,
    bought: (time: string) => `Bought, ${time}`,
    empty: 'No deals yet',
    hint: 'They will appear when somebody buys something',
  },
)

export function LastDeals({ trades }: { trades: Trade[] }) {
  const t = useTexts()
  const format = useFormat()
  return (
    <Card
      title={t.title}
      actions={
        <LinkButton to="/deals" size="small" look="quiet" icon={ArrowRight}>
          {t.all}
        </LinkButton>
      }
    >
      {trades.length === 0 && (
        <Empty icon={Receipt} title={t.empty}>
          {t.hint}
        </Empty>
      )}
      <ul className={css.deals}>
        {trades.map((trade) => (
          <li key={trade.id}>
            <ItemCell item={trade.item} size={40}>
              {trade.sale ? t.sold(format.moment(trade.sale.made_at)) : t.bought(format.moment(trade.purchase!.made_at))}
            </ItemCell>
            <span className={css.money}>
              {trade.sale ? format.profit(trade.sale.money) : format.profit(-trade.purchase!.money)}
              {trade.sale && trade.profit !== null && <small className={trade.profit >= 0 ? css.good : css.bad}>{format.profit(trade.profit)}</small>}
            </span>
          </li>
        ))}
      </ul>
    </Card>
  )
}
