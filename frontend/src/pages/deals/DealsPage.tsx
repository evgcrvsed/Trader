import { ReceiptText } from 'lucide-react'
import { useRef } from 'react'

import { useDeals } from '@/api/queries'
import { NothingYet } from '@/app/NothingYet'
import { Page } from '@/app/Page'
import { useUrlFilters } from '@/app/useUrlFilters'
import { defineTexts, useFormat } from '@/i18n'
import { Note, NothingFound, Pager, QueryState } from '@/ui'

import { DealsFilters, KINDS } from './DealsFilters'
import css from './DealsPage.module.css'
import { DealsTable } from './DealsTable'
import { IncomeChart } from './IncomeChart'
import { NoDeals } from './NoDeals'
import { Totals } from './Totals'

const useTexts = defineTexts(
  {
    title: 'Сделки',
    hint: 'Сколько заработано и на чём. Покупка и продажа одной вещи собраны в одну строку',
    loading: (date: string) => `Загружены ещё не все старые сделки, поэтому заработок пока не полный. Уже есть всё с ${date}, остальное бот добавляет, пока работает`,
    none: 'Сделок пока нет',
    noneHint: 'Бот возьмёт из Steam всё, что куплено и продано на маркете. Первые сделки появятся через пару минут после запуска',
  },
  {
    title: 'Deals',
    hint: 'How much was earned and on what. The purchase and the sale of one item share a row',
    loading: (date: string) => `Not all of the older deals are loaded, so the earnings are not complete yet. Everything since ${date} is here, the bot adds the rest while it works`,
    none: 'No deals yet',
    noneHint: 'The bot will take everything you bought and sold on the market from Steam. The first deals appear a couple of minutes after the start',
  },
)

/** Сделки: сколько заработано и на чём. */
export function DealsPage() {
  const t = useTexts()
  const format = useFormat()
  const filters = useUrlFilters({ kind: 'all', q: '', page: '1' })
  const { q } = filters.values
  const kind = KINDS.find((name) => name === filters.values.kind) ?? 'all'
  const page = Math.max(1, Number(filters.values.page) || 1)
  const deals = useDeals({ kind, q, page })
  const list = useRef<HTMLDivElement>(null)

  return (
    <Page title={t.title} hint={t.hint}>
      <QueryState query={deals} lines={8}>
        {(data) =>
          data.since === null ? (
            <NothingYet icon={ReceiptText} title={t.none}>
              {t.noneHint}
            </NothingYet>
          ) : (
            <>
              {data.is_loading && <Note>{t.loading(format.fullDate(data.since))}</Note>}
              <div className={css.summary}>
                <Totals deals={data} />
                <IncomeChart />
              </div>
              <DealsFilters kind={kind} q={q} onKind={filters.set('kind')} onSearch={filters.set('q')} ref={list} />
              {data.rows.length > 0 ? (
                <DealsTable trades={data.rows} kind={kind} isStale={deals.isPlaceholderData} />
              ) : q || kind === 'all' ? (
                <NothingFound onReset={filters.reset} />
              ) : (
                <NoDeals kind={kind} />
              )}
              <Pager page={page} size={data.page_size} count={data.count} listRef={list} onChange={(next) => filters.set('page')(String(next))} />
            </>
          )
        }
      </QueryState>
    </Page>
  )
}
