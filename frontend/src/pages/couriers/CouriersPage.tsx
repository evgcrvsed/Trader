import { useCouriers, useSettings } from '@/api/queries'
import { useUrlFilters } from '@/app/useUrlFilters'
import { defineTexts, en, ru } from '@/i18n'
import { NothingFound, Pager, QueryState, SearchField, Segmented, Toolbar } from '@/ui'

import { Bought } from './Bought'
import { CouriersFrame } from './CouriersFrame'
import css from './CouriersPage.module.css'
import { CourierTable } from './CourierTable'
import { HowItWorks } from './HowItWorks'
import { NoCouriers } from './NoCouriers'

const useTexts = defineTexts(
  {
    show: 'Каких курьеров показать',
    good: 'Только выгодные',
    all: 'Все',
    search: 'Курьер или гем',
    checked: (lots: number, checked: number, total: number) =>
      `Проверено видов: ${ru.number(checked)}${ru.NBSP}из${ru.NBSP}${ru.number(total)}, на продаже ${ru.count(lots, 'курьер', 'курьера', 'курьеров')} с гемами`,
  },
  {
    show: 'Which couriers to show',
    good: 'Worth buying',
    all: 'All',
    search: 'Courier or gem',
    checked: (lots: number, checked: number, total: number) =>
      `Kinds checked: ${en.number(checked)}${en.NBSP}of${en.NBSP}${en.number(total)}, ${en.count(lots, 'courier', 'couriers')} with gems on sale`,
  },
)

/** Курьеры Dota 2: есть ли такой, чей гем стоит дороже его самого. */
export function CouriersPage() {
  const t = useTexts()
  const filters = useUrlFilters({ show: 'good', q: '', page: '1' })
  const { q, show } = filters.values
  const isAll = show === 'all'
  const page = Math.max(1, Number(filters.values.page) || 1)
  const query = useCouriers({ q, is_all: isAll, page })
  const switches = useSettings().data?.switches

  return (
    <CouriersFrame>
      <QueryState query={query} lines={8}>
        {(couriers) => (
          <>
            {couriers.bought.length > 0 && <Bought couriers={couriers.bought} />}
            <HowItWorks hammer={couriers.hammer} isBuying={Boolean(switches?.couriers && switches.courier_buying)} />
            {couriers.lots > 0 && (
              <Toolbar>
                <Segmented
                  label={t.show}
                  value={isAll ? 'all' : 'good'}
                  onChange={filters.set('show')}
                  options={[
                    { value: 'good', label: t.good },
                    { value: 'all', label: t.all },
                  ]}
                />
                <SearchField value={q} onChange={filters.set('q')} placeholder={t.search} />
                <p className={css.checked}>{t.checked(couriers.lots, couriers.checked, couriers.total)}</p>
              </Toolbar>
            )}
            {couriers.rows.length > 0 ? (
              <CourierTable couriers={couriers.rows} hammer={couriers.hammer.price} isStale={query.isPlaceholderData} />
            ) : isAll && q ? (
              <NothingFound onReset={() => filters.set('q')('')} />
            ) : (
              <NoCouriers couriers={couriers} isSearch={q !== ''} onShowAll={() => filters.set('show')('all')} />
            )}
            <Pager page={page} size={couriers.page_size} count={couriers.count} onChange={(next) => filters.set('page')(String(next))} />
          </>
        )}
      </QueryState>
    </CouriersFrame>
  )
}
