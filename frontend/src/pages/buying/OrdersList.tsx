import { useOrders, useSettings, type OrdersFilter } from '@/api/queries'
import { useUrlFilters } from '@/app/useUrlFilters'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { FlipTable } from '@/pages/flips/FlipTable'
import { Summary } from '@/pages/flips/Summary'
import { useFlipSorts } from '@/pages/flips/useFlipSorts'
import { Note, NothingFound, Pager, Picker, QueryState, SearchField, Toolbar } from '@/ui'

import { BuyingFrame } from './BuyingFrame'
import { NoOrders } from './NoOrders'
import { NoPrices } from './NoPrices'
import { Totals } from './Totals'
import { useKnownOrders } from './useKnownOrders'

const useTexts = defineTexts(
  {
    sort: 'Порядок',
    newest: 'недавно поставлены',
    next: 'как поставит бот',
    found: (count: number, sum: string) => `Нашлось ${ru.number(count)} на ${sum}`,
    profit: (sum: string) => `Если каждая сработает по разу, заработаешь ${sum}`,
    help: 'Одни заявки срабатывают раз в месяц, другие раз в год, а какие-то ни разу. Раз в день бот перепроверяет каждую: невыгодную снимает, а если цена изменилась, переставляет',
    extra: (count: number) =>
      `${ru.plural(count, { one: 'Подходит', other: 'Подходят' })} ещё ${ru.count(count, 'предмет', 'предмета', 'предметов')}, но места для них нет`,
    extraText: (sum: string) => `Steam разрешает держать заявок на десять балансов, у тебя это ${sum}. Бот выбирает самое выгодное`,
  },
  {
    sort: 'Sort by',
    newest: 'placed recently',
    next: 'as the bot will place them',
    found: (count: number, sum: string) => `Found ${en.number(count)} worth ${sum}`,
    profit: (sum: string) => `If each one is filled once, you earn ${sum}`,
    help: 'Some orders are filled once a month, others once a year, and some never. The bot checks each one again every day: it cancels what no longer pays off and places the order anew when the price has changed',
    extra: (count: number) => `${en.count(count, 'more item fits', 'more items fit')}, but there is no room for them`,
    extraText: (sum: string) => `Steam allows orders worth ten balances, for you it is ${sum}. The bot picks the most profitable`,
  },
)

/** Заявки: те, что уже стоят в Steam, или те, что бот ещё поставит. */
export function OrdersList({ show }: Pick<OrdersFilter, 'show'>) {
  const t = useTexts()
  const format = useFormat()
  const sorts = useFlipSorts()
  const filters = useUrlFilters({ q: '', sort: '', page: '1' })
  const { q, sort } = filters.values
  const page = Number(filters.values.page)
  const query = useOrders({ show, q, sort: sort as OrdersFilter['sort'], page })
  const known = useKnownOrders(query.data)
  const isStanding = show === 'standing'
  const settings = useSettings().data

  return (
    <BuyingFrame orders={known}>
      {settings && (settings.switches.buying || !isStanding) && <NoPrices games={settings.buying.games} />}
      {known && (known.standing > 0 || known.bought > 0) && <Totals orders={known} />}
      <QueryState query={query} lines={8}>
        {(orders) => (
          <>
            {!isStanding && orders.extra > 0 && orders.allowed !== null && (
              <Note title={t.extra(orders.extra)}>{t.extraText(format.bigMoney(orders.allowed))}</Note>
            )}
            {(orders.count > 0 || q) && (
              <Toolbar>
                <SearchField value={q} onChange={filters.set('q')} />
                <Picker label={t.sort} value={sort} onChange={filters.set('sort')} options={[{ value: '', label: isStanding ? t.newest : t.next }, ...sorts]} />
                {orders.count > 0 && (
                  <Summary help={t.help}>
                    {q && !query.isPlaceholderData ? t.found(orders.count, format.bigMoney(orders.found_total)) : t.profit(format.bigMoney(orders.found_profit))}
                  </Summary>
                )}
              </Toolbar>
            )}
            {orders.count > 0 ? (
              <>
                <FlipTable flips={orders.rows} isStale={query.isPlaceholderData} withYear={sort === 'year'} />
                <Pager page={page} size={orders.page_size} count={orders.count} onChange={(next) => filters.set('page')(String(next))} />
              </>
            ) : q ? (
              <NothingFound onReset={filters.reset} />
            ) : (
              <NoOrders orders={orders} isStanding={isStanding} />
            )}
          </>
        )}
      </QueryState>
    </BuyingFrame>
  )
}
