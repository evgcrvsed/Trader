import { useQueryClient } from '@tanstack/react-query'
import { Gem, RotateCcw } from 'lucide-react'

import { request } from '@/api/client'
import { useAction } from '@/api/queries'
import type { Skipped } from '@/api/types'
import { defineTexts, useFormat } from '@/i18n'
import { Button, ItemCell, LinkButton, Small, Table, useToast, type Column } from '@/ui'

import { describe } from './lots'

const useTexts = defineTexts(
  {
    item: 'Предмет',
    price: 'Цена',
    priceHint: 'Столько стоил самый дешёвый лот на маркете, когда бот смотрел в последний раз',
    until: 'Проверит снова',
    gems: 'Ждёт, пока вынешь гемы',
    couriers: 'К курьерам',
    sooner: 'Проверить раньше',
    returned: (title: string) => `Бот посмотрит на «${title}», когда в следующий раз будет проверять цены`,
  },
  {
    item: 'Item',
    price: 'Price',
    priceHint: 'The cheapest listing on the market when the bot last looked',
    until: 'Next check',
    gems: 'Waiting for you to extract the gems',
    couriers: 'To the couriers',
    sooner: 'Check sooner',
    returned: (title: string) => `The bot will look at “${title}” the next time it checks prices`,
  },
)

/** Отложенные предметы. У курьера с гемами срока нет: его продадут, когда гемы вынуты. */
export function SkippedTable({ rows }: { rows: Skipped[] }) {
  const t = useTexts()
  const format = useFormat()

  const columns: Column<Skipped>[] = [
    { key: 'item', title: t.item, render: ({ item, has_gems: hasGems }) => <ItemCell item={item}>{hasGems ? item.game : describe(item)}</ItemCell> },
    { key: 'price', title: t.price, hint: t.priceHint, isNumber: true, render: ({ price }) => (price === null ? '—' : format.money(price)) },
    {
      key: 'until',
      title: t.until,
      render: ({ until, has_gems: hasGems }) =>
        hasGems ? (
          t.gems
        ) : (
          <>
            {format.moment(until)}
            <Small>{format.fromNow(until)}</Small>
          </>
        ),
    },
    {
      key: 'action',
      title: '',
      isAction: true,
      render: (row) =>
        row.has_gems ? (
          <LinkButton to="/couriers" size="small" icon={Gem}>
            {t.couriers}
          </LinkButton>
        ) : (
          <CheckSooner row={row} />
        ),
    },
  ]
  return <Table columns={columns} rows={rows} getKey={(row) => row.id} />
}

/** Предмет уходит из отложенных, и бот проверит его вместе с остальными. */
function CheckSooner({ row }: { row: Skipped }) {
  const t = useTexts()
  const toast = useToast()
  const client = useQueryClient()
  const check = useAction(() => request('DELETE', `/skipped/${row.id}`), {
    onSuccess: () => {
      toast.show(t.returned(row.item.title))
      return Promise.all([['skipped'], ['home']].map((queryKey) => client.invalidateQueries({ queryKey })))
    },
  })
  return (
    <Button size="small" icon={RotateCcw} isBusy={check.isPending} onClick={() => check.mutate()}>
      {t.sooner}
    </Button>
  )
}
