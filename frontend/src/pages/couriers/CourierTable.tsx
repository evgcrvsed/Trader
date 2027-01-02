import type { Courier } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { ItemCell, Small, Table, type Column } from '@/ui'

import { CourierDetails } from './CourierDetails'
import css from './CourierTable.module.css'
import { sortGems } from './sortGems'

const useTexts = defineTexts(
  {
    courier: 'Курьер',
    found: (time: string) => `найден ${time}`,
    price: 'Цена',
    priceHint: 'Столько спишется с тебя, комиссия Steam уже внутри',
    gems: 'Гемы внутри',
    gemsHint: 'За столько их покупают на самом деле: это обычная цена за месяц, а если давно не брали, то за год. Но не дороже самого дешёвого лота',
    sold: (price: string, count: number) => `${price}, ${ru.count(count, 'продажа', 'продажи', 'продаж')} за год`,
    notSold: 'за год никто не купил',
    profit: 'Заработок',
    profitHint:
      'Сколько останется, если вынуть только самый дорогой гем. Курьер, молот и комиссия Steam уже вычтены.\n\nВыйдут ли все гемы, заранее не известно, поэтому остальные сюда не входят',
    all: (count: number, sum: string) => `если ${count === 2 ? 'оба' : 'все'}: ${sum}`,
  },
  {
    courier: 'Courier',
    found: (time: string) => `found ${time}`,
    price: 'Price',
    priceHint: 'What you pay, the Steam fee is already included',
    gems: 'Gems inside',
    gemsHint: 'What people really pay for them: the usual price over a month, or over a year when nobody has bought lately. But never above the cheapest listing',
    sold: (price: string, count: number) => `${price}, ${en.count(count, 'sale', 'sales')} a year`,
    notSold: 'nobody bought it in a year',
    profit: 'Profit',
    profitHint:
      'What is left if only the most expensive gem comes out. The courier, the hammer and the Steam fee are already taken off.\n\nNobody knows beforehand whether all the gems come out, so the others are not counted',
    all: (count: number, sum: string) => `with ${count === 2 ? 'both' : 'all'}: ${sum}`,
  },
)

interface CourierTableProps {
  couriers: Courier[]
  hammer: number
  isStale: boolean
}

/** Курьеры на продаже и что останется, если вынуть из них гемы. */
export function CourierTable({ couriers, hammer, isStale }: CourierTableProps) {
  const t = useTexts()
  const format = useFormat()

  const columns: Column<Courier>[] = [
    { key: 'courier', title: t.courier, render: (courier) => <ItemCell item={courier.item}>{t.found(format.moment(courier.found_at))}</ItemCell> },
    { key: 'price', title: t.price, hint: t.priceHint, isNumber: true, render: (courier) => format.money(courier.price) },
    {
      key: 'gems',
      title: t.gems,
      hint: t.gemsHint,
      isLong: true,
      render: (courier) => (
        <ul className={css.gems}>
          {sortGems(courier).map((gem) => (
            <li key={gem.name}>
              <a href={gem.url} target="_blank" rel="noreferrer">
                {gem.name}
              </a>
              <Small>{gem.price ? t.sold(format.money(gem.price), gem.sold_year) : t.notSold}</Small>
            </li>
          ))}
        </ul>
      ),
    },
    {
      key: 'profit',
      title: t.profit,
      hint: t.profitHint,
      isNumber: true,
      render: (courier) => (
        <span className={css.expected}>
          {format.profit(courier.profit)}
          {courier.gems.length > 1 && <Small>{t.all(courier.gems.length, format.profit(courier.full_profit))}</Small>}
        </span>
      ),
    },
  ]

  return (
    <Table
      columns={columns}
      rows={couriers}
      getKey={(courier) => courier.id}
      isStale={isStale}
      renderDetails={(courier) => <CourierDetails courier={courier} hammer={hammer} />}
    />
  )
}
