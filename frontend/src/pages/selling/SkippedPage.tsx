import { PackageCheck } from 'lucide-react'

import { useSettings, useSkipped } from '@/api/queries'
import type { Skipped } from '@/api/types'
import { useUrlFilters } from '@/app/useUrlFilters'
import { defineTexts, useFormat } from '@/i18n'
import { Empty, Note, NothingFound, Pager, QueryState } from '@/ui'

import { isFound, ItemToolbar } from './ItemToolbar'
import { SellingFrame } from './SellingFrame'
import { SkippedTable } from './SkippedTable'

const PAGE_SIZE = 50

const useTexts = defineTexts(
  {
    about:
      'Эти предметы стоят почти самую низкую цену, какую разрешает Steam. Таких лотов тысячи, и их почти не покупают, поэтому бот их не выставляет. Когда подойдёт срок, он сам проверит, не подорожали ли они.',
    limit: (price: string) => `По настройкам сюда попадает и всё, что стоит не дороже ${price}.`,
    emptyTitle: 'Таких предметов нет',
    empty: 'Сюда попадает то, что стоит почти самую низкую цену, какую разрешает Steam: такое почти не покупают',
  },
  {
    about:
      'These items cost almost the lowest price Steam allows. There are thousands of such listings and hardly anybody buys them, so the bot does not list them. When the time comes, it checks by itself whether the price has gone up.',
    limit: (price: string) => `By your settings everything that costs ${price} or less is here too.`,
    emptyTitle: 'No such items',
    empty: 'Items that cost almost the lowest price Steam allows end up here: hardly anybody buys them',
  },
)

/** Что бот пока не продаёт и когда посмотрит на это снова. */
export function SkippedPage() {
  const t = useTexts()
  const skipped = useSkipped()
  return (
    <SellingFrame>
      <QueryState query={skipped} lines={8}>
        {(rows) =>
          rows.length ? (
            <SkippedList rows={rows} />
          ) : (
            <Empty icon={PackageCheck} title={t.emptyTitle}>
              {t.empty}
            </Empty>
          )
        }
      </QueryState>
    </SellingFrame>
  )
}

function SkippedList({ rows }: { rows: Skipped[] }) {
  const t = useTexts()
  const format = useFormat()
  const limit = useSettings().data?.selling.min_price
  const filters = useUrlFilters({ q: '', game: '', page: '1' })

  // Сверху курьеры, которые ждут владельца: с остальным бот справится сам
  const found = rows.filter((row) => isFound(row.item, filters.values)).sort((one, other) => Number(other.has_gems) - Number(one.has_gems))
  const last = Math.ceil(found.length / PAGE_SIZE)
  const page = Math.max(1, Math.min(last, Number(filters.values.page) || 1))

  return (
    <>
      <Note>
        {t.about} {limit ? t.limit(format.money(limit)) : ''}
      </Note>
      <ItemToolbar items={rows.map((row) => row.item)} filters={filters} />
      {found.length ? <SkippedTable rows={found.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)} /> : <NothingFound onReset={filters.reset} />}
      <Pager page={page} size={PAGE_SIZE} count={found.length} onChange={(next) => filters.set('page')(String(next))} />
    </>
  )
}
