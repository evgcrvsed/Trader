import type { Trade, TradeKind } from '@/api/types'
import { defineTexts, useFormat } from '@/i18n'
import { DemandBadge, ItemCell, Small, Table, type Column } from '@/ui'

import css from './DealsTable.module.css'
import { Explanation } from './Explanation'
import { useDealDate } from './useDealDate'

/** Колонки, в которых у таких сделок всегда пусто */
const EMPTY: Partial<Record<TradeKind, string[]>> = { sales: ['bought', 'profit'], own: ['sold', 'profit'] }

const useTexts = defineTexts(
  {
    item: 'Предмет',
    demand: 'спрос:',
    bought: 'Куплено',
    boughtHint: 'Сколько заплачено на маркете вместе с комиссией',
    sold: 'Продано',
    soldHint: 'Сколько пришло в кошелёк. Покупатель платит больше: обычно 13% забирают Steam и игра, а с дешёвых вещей доля больше. Серым показано то, что ещё не продано',
    profit: 'Заработок',
    profitHint: 'Сколько пришло минус сколько заплачено. Серым показано то, что заработаешь, если вещь купят по нынешней цене',
    willCome: (sum: string) => `придёт ${sum}`,
    onSale: (price: string) => `на продаже за ${price}`,
    about: (sum: string) => `придёт около ${sum}`,
    from: (when: string) => `продам с ${when}`,
    soon: 'скоро выставлю',
    notListed: 'ещё не на продаже',
    own: 'для себя',
    ifSold: 'если купят сейчас',
    forecast: 'по нынешней цене',
  },
  {
    item: 'Item',
    demand: 'demand:',
    bought: 'Bought',
    boughtHint: 'What was paid on the market, fee included',
    sold: 'Sold',
    soldHint: 'What came to the wallet. The buyer pays more: Steam and the game usually take 13%, and a bigger share of cheap items. What is not sold yet is grey',
    profit: 'Profit',
    profitHint: 'What came in minus what was paid. Grey is what you will earn if the item is bought at today’s price',
    willCome: (sum: string) => `you get ${sum}`,
    onSale: (price: string) => `on sale for ${price}`,
    about: (sum: string) => `you get about ${sum}`,
    from: (when: string) => `will sell from ${when}`,
    soon: 'will be listed soon',
    notListed: 'not on sale yet',
    own: 'for myself',
    ifSold: 'if bought now',
    forecast: 'at today’s price',
  },
)

interface DealsTableProps {
  trades: Trade[]
  kind: TradeKind
  isStale: boolean
}

/** Сделки построчно. Полученное яркое, ожидаемое приглушено. */
export function DealsTable({ trades, kind, isStale }: DealsTableProps) {
  const t = useTexts()
  const columns: Column<Trade>[] = [
    { key: 'item', title: t.item, render: (trade) => <Thing trade={trade} /> },
    { key: 'bought', title: t.bought, hint: t.boughtHint, isNumber: true, render: (trade) => <Bought trade={trade} /> },
    { key: 'sold', title: t.sold, hint: t.soldHint, isNumber: true, render: (trade) => <Sold trade={trade} /> },
    { key: 'profit', title: t.profit, hint: t.profitHint, isNumber: true, render: (trade) => <Profit trade={trade} /> },
  ]
  return (
    <Table
      columns={columns.filter(({ key }) => !EMPTY[kind]?.includes(key))}
      rows={trades}
      getKey={(trade) => trade.id}
      renderDetails={(trade) => <Explanation trade={trade} />}
      isStale={isStale}
    />
  )
}

interface CellProps {
  trade: Trade
}

/** Предмет, а у того, что мы перепродаём, ещё и спрос: без него ожидаемый заработок обещал бы лишнее. */
function Thing({ trade }: CellProps) {
  const t = useTexts()
  const { demand } = trade
  return (
    <ItemCell item={trade.item}>
      {demand && (
        <>
          {trade.item.game}, {t.demand} <DemandBadge demand={demand} />
        </>
      )}
    </ItemCell>
  )
}

function Bought({ trade: { purchase } }: CellProps) {
  const format = useFormat()
  const when = useDealDate()
  if (!purchase) return <span className={css.quiet}>—</span>
  return (
    <>
      {format.money(purchase.money)}
      <Small>{when(purchase.made_at)}</Small>
    </>
  )
}

function Sold({ trade: { sale, lot_price: price, lot_income: income, forecast_income: forecast, sellable_at: sellableAt, is_own: isOwn } }: CellProps) {
  const t = useTexts()
  const format = useFormat()
  const when = useDealDate()
  if (sale) {
    return (
      <>
        {format.money(sale.money)}
        <Small>{when(sale.made_at)}</Small>
      </>
    )
  }
  const listing = sellableAt ? t.from(format.moment(sellableAt)) : t.soon
  if (forecast !== null) {
    return (
      <div className={css.quiet}>
        {t.about(format.money(forecast))}
        <Small>{listing}</Small>
      </div>
    )
  }
  if (price === null || income === null) return <span className={css.quiet}>{isOwn ? t.own : sellableAt ? listing : t.notListed}</span>
  return (
    <div className={css.quiet}>
      {t.willCome(format.money(income))}
      <Small>{t.onSale(format.money(price))}</Small>
    </div>
  )
}

function Profit({ trade: { profit, purchase, is_expected: isExpected, forecast_income: forecast } }: CellProps) {
  const t = useTexts()
  const format = useFormat()
  if (profit === null || !purchase) return <span className={css.quiet}>—</span>
  const share = purchase.money > 0 && `${profit > 0 ? '+' : ''}${format.percent((profit / purchase.money) * 100)}`
  return (
    <div className={isExpected ? css.quiet : profit < 0 ? css.bad : css.good}>
      <strong>{format.profit(profit)}</strong>
      <Small>{[share, isExpected && (forecast === null ? t.ifSold : t.forecast)].filter(Boolean).join(', ')}</Small>
    </div>
  )
}
