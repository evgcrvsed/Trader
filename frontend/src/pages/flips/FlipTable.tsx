import type { Flip } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { DemandBadge, ItemCell, Small, Table, type Column } from '@/ui'

import { FlipDetails } from './FlipDetails'
import css from './FlipTable.module.css'

const useTexts = defineTexts(
  {
    item: 'Предмет',
    since: (time: string) => `стоит с ${time}`,
    order: 'Наша заявка',
    orderHint:
      'Столько заплатим тому, кто согласится продать сразу. Это всегда больше самой высокой чужой заявки: продают тому, кто платит дороже. Если нас перебили, бот поднимает цену, а когда это уже невыгодно, снимает заявку',
    stands: 'первая в очереди',
    willBe: 'встанет первой',
    others: (price: string) => `сейчас дают ${price}`,
    sale: 'Продадим за',
    saleHint:
      'Обычная цена предмета за месяц или за год, смотря какая ниже. Если сейчас есть лоты дешевле, считаем по ним.\n\nПод ценой видно спрос: горячее покупают каждый день, среднее хотя бы раз в неделю, холодное реже',
    profit: 'Заработок',
    profitHint: 'Сколько останется, когда предмет купят. Цена покупки и комиссия Steam уже вычтены, процент считаем от вложенных денег',
    year: 'Было бы за год',
    yearHint:
      'Проверка на прошлом: бот весь год держал бы одну такую заявку и продавал купленное по обычной цене. Другие тоже ставят заявки, поэтому на деле достанется только часть, иногда маленькая',
    trades: (count: number) => (count ? ru.count(count, 'сделка', 'сделки', 'сделок') : 'ни одной сделки'),
  },
  {
    item: 'Item',
    since: (time: string) => `placed ${time}`,
    order: 'Our order',
    orderHint:
      'What we pay to somebody who agrees to sell right away. It is always above the highest order of others: people sell to whoever pays most. If somebody outbids us, the bot raises the price, and when that no longer pays off, it cancels the order',
    stands: 'first in line',
    willBe: 'will be first in line',
    others: (price: string) => `best offer ${price}`,
    sale: 'We sell at',
    saleHint:
      'The usual price of the item over a month or a year, whichever is lower. If there are cheaper listings now, we go by them.\n\nBelow the price is the demand: hot items are bought every day, warm ones at least once a week, cold ones less often',
    profit: 'Profit',
    profitHint: 'What is left when somebody buys the item. The purchase price and the Steam fee are already taken off, the percent is of the money put in',
    year: 'Last year estimate',
    yearHint:
      'A check on the past: the bot would keep one such order all year and resell at the usual price. Others place orders too, so in real life only a part of it comes to us, sometimes a small one',
    trades: (count: number) => (count ? en.count(count, 'deal', 'deals') : 'no deals'),
  },
)

interface FlipTableProps {
  flips: Flip[]
  isStale: boolean
  withYear?: boolean // показать и то, сколько вышло бы за прошлый год
}

/** Что купить и перепродать. Нажал на строку — увидел, откуда взялись цифры. */
export function FlipTable({ flips, isStale, withYear }: FlipTableProps) {
  const t = useTexts()
  const format = useFormat()

  const columns: Column<Flip>[] = [
    {
      key: 'item',
      title: t.item,
      render: ({ item, placed_at: since }) => <ItemCell item={item}>{[item.game, item.kind, since && t.since(format.moment(since))].filter(Boolean).join(' · ')}</ItemCell>,
    },
    {
      key: 'order',
      title: t.order,
      hint: t.orderHint,
      isNumber: true,
      render: (flip) => (
        <>
          {format.money(flip.cost)}
          <Small>{flip.is_first ? (flip.placed_at ? t.stands : t.willBe) : t.others(format.money(flip.best_order))}</Small>
        </>
      ),
    },
    {
      key: 'sale',
      title: t.sale,
      hint: t.saleHint,
      isNumber: true,
      render: (flip) => (
        <>
          {format.money(flip.sale_price)}
          <span className={css.demand}>
            <DemandBadge demand={flip.demand} />
          </span>
        </>
      ),
    },
    {
      key: 'profit',
      title: t.profit,
      hint: t.profitHint,
      isNumber: true,
      render: (flip) => (
        <span className={css.expected}>
          {format.profit(flip.profit)}
          <Small>{format.percent(flip.margin)}</Small>
        </span>
      ),
    },
  ]
  if (withYear) {
    columns.push({
      key: 'year',
      title: t.year,
      hint: t.yearHint,
      isNumber: true,
      render: (flip) => (
        <span className={css.expected}>
          {flip.trades ? format.profit(flip.trades_profit ?? 0) : '—'}
          <Small>{flip.trades !== null && t.trades(flip.trades)}</Small>
        </span>
      ),
    })
  }

  return (
    <div className={`${css.table} ${withYear ? css.withYear : ''}`}>
      <Table columns={columns} rows={flips} getKey={({ item }) => `${item.app_id}/${item.name}`} isStale={isStale} renderDetails={(flip) => <FlipDetails flip={flip} />} />
    </div>
  )
}
