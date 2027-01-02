import { X } from 'lucide-react'
import { useState } from 'react'

import { useLots } from '@/api/queries'
import type { Demand, Lot } from '@/api/types'
import { useUrlFilters } from '@/app/useUrlFilters'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Button, NothingFound, Picker, QueryState } from '@/ui'

import { isFound, ItemToolbar } from './ItemToolbar'
import { LotCard } from './LotCard'
import { LotDialog } from './LotDialog'
import { countLots, sumIncome } from './lots'
import css from './LotsPage.module.css'
import { LotStats } from './LotStats'
import { NothingOnSale } from './NothingOnSale'
import { SellingFrame } from './SellingFrame'

const DEMANDS: Demand[] = ['hot', 'warm', 'cold']

/** Горячие впереди, а о ком ещё не известно, те в конце. */
const getPlace = ({ demand }: Lot) => (demand ? DEMANDS.indexOf(demand) : DEMANDS.length)

const SORTS = {
  soon: (one: Lot, other: Lot) => getPlace(one) - getPlace(other) || other.income - one.income,
  income: (one: Lot, other: Lot) => other.income - one.income,
  fresh: (one: Lot, other: Lot) => Date.parse(other.listed_at) - Date.parse(one.listed_at),
  cheap: (one: Lot, other: Lot) => one.price - other.price,
}
type Sort = keyof typeof SORTS

const useTexts = defineTexts(
  {
    demand: 'Спрос',
    demands: { any: 'любой', hot: 'горячий', warm: 'средний', cold: 'холодный' },
    sort: 'Порядок',
    sorts: { soon: 'быстрее купят', income: 'больше придёт', fresh: 'недавно выставлены', cheap: 'дешевле' },
    found: (count: number, income: string) => `Нашлось ${ru.count(count, 'лот', 'лота', 'лотов')}, придёт ${income}`,
    reset: 'Показать все',
  },
  {
    demand: 'Demand',
    demands: { any: 'any', hot: 'hot', warm: 'warm', cold: 'cold' },
    sort: 'Sort by',
    sorts: { soon: 'hot demand first', income: 'biggest sum first', fresh: 'newest first', cheap: 'cheapest first' },
    found: (count: number, income: string) => `${en.count(count, 'listing', 'listings')} found, you get ${income}`,
    reset: 'Show all',
  },
)

/** Что стоит на маркете и сколько за это придёт. */
export function LotsPage() {
  const lots = useLots()
  return (
    <SellingFrame>
      <QueryState query={lots} lines={8}>{(all) => (all.length ? <Lots lots={all} /> : <NothingOnSale />)}</QueryState>
    </SellingFrame>
  )
}

function Lots({ lots }: { lots: Lot[] }) {
  const t = useTexts()
  const format = useFormat()
  const filters = useUrlFilters({ q: '', game: '', demand: '', sort: 'soon' })
  const [opened, setOpened] = useState<Lot | null>(null)
  const { demand, sort } = filters.values
  const shown = lots
    .filter((lot) => isFound(lot.item, filters.values) && (!demand || lot.demand === demand))
    .sort(SORTS[sort as Sort] ?? SORTS.soon)

  return (
    <>
      <LotStats lots={lots} />
      <ItemToolbar items={lots.map((lot) => lot.item)} filters={filters}>
        <Picker
          label={t.demand}
          value={demand}
          onChange={filters.set('demand')}
          options={[{ value: '', label: t.demands.any }, ...DEMANDS.map((value) => ({ value, label: t.demands[value] }))]}
        />
        <Picker
          label={t.sort}
          value={sort}
          onChange={filters.set('sort')}
          options={(Object.keys(SORTS) as Sort[]).map((value) => ({ value, label: t.sorts[value] }))}
        />
      </ItemToolbar>
      {shown.length === 0 && <NothingFound onReset={filters.reset} />}
      {shown.length > 0 && shown.length < lots.length && (
        <p className={css.found}>
          {t.found(countLots(shown), format.money(sumIncome(shown)))}
          <Button look="quiet" size="small" icon={X} onClick={filters.reset}>
            {t.reset}
          </Button>
        </p>
      )}
      <ul className={css.lots}>
        {shown.map((lot) => (
          <LotCard key={lot.id} lot={lot} onOpen={() => setOpened(lot)} />
        ))}
      </ul>
      {opened && <LotDialog lot={opened} onClose={() => setOpened(null)} />}
    </>
  )
}
