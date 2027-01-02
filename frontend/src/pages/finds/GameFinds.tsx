import { Hourglass, ScanSearch } from 'lucide-react'
import { useSearchParams } from 'react-router'

import { useFinds, type FindsFilter } from '@/api/queries'
import type { FlipSort, ParsedGame } from '@/api/types'
import { useUrlFilters } from '@/app/useUrlFilters'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { FlipTable } from '@/pages/flips/FlipTable'
import { Summary } from '@/pages/flips/Summary'
import { useFlipSorts } from '@/pages/flips/useFlipSorts'
import { Empty, NothingFound, Pager, Picker, QueryState, SearchField, Switch, Toolbar } from '@/ui'

const DEMANDS: FindsFilter['demand'][] = ['any', 'warm', 'hot']
const MARGINS = [30, 40, 70, 100] // меньший заработок съест любая просадка цены, такого бэкенд и не отдаёт

const useTexts = defineTexts(
  {
    demand: 'Спрос',
    demands: { any: 'любой', warm: 'не холодный', hot: 'горячий' },
    margin: 'Заработок',
    from: (percent: string) => `от ${percent}`,
    sort: 'Порядок',
    tested: 'Окупались в прошлом году',
    found: (count: number) => `${ru.plural(count, { one: 'Нашёлся', other: 'Нашлось' })} ${ru.count(count, 'предмет', 'предмета', 'предметов')}`,
    year: (profit: string, total: string) => `. За прошлый год вместе принесли бы ${profit}, на все заявки нужно ${total}`,
    yearHelp: 'Столько вышло бы, если бы каждая дешёвая продажа досталась нам. Другие тоже ставят заявки, поэтому на деле выйдет только часть, иногда маленькая.\n\n',
    priced: (count: number) =>
      `Бот выбирает из ${ru.count(count, 'предмета', 'предметов', 'предметов')}, цены которых уже знает. Остальные он пропускает: их почти не покупают или на них не заработать.`,
    soon: 'Пока показывать нечего',
    soonText: 'Выгодное появится тут само, как только бот узнает цены',
    nothing: 'Ничего выгодного не нашлось',
    nothingText: 'Тут бывает только то, на чём выходит от 30%. Меньшее съела бы любая просадка цены',
  },
  {
    demand: 'Demand',
    demands: { any: 'any', warm: 'not cold', hot: 'hot' },
    margin: 'Profit',
    from: (percent: string) => `${percent} and up`,
    sort: 'Sort by',
    tested: 'Paid off last year',
    found: (count: number) => `Found ${en.count(count, 'item', 'items')}`,
    year: (profit: string, total: string) => `. Together they would have brought ${profit} last year, all the orders need ${total}`,
    yearHelp: 'That is how much it would be if every cheap sale had come to us. Others place orders too, so in real life only a part of it does, sometimes a small one.\n\n',
    priced: (count: number) =>
      `The bot picks from ${en.count(count, 'item', 'items')} whose prices it already knows. It skips the rest: hardly anybody buys them, or reselling them earns nothing.`,
    soon: 'Nothing to show yet',
    soonText: 'Good deals will appear here by themselves as soon as the bot knows the prices',
    nothing: 'No good deals found',
    nothingText: 'Only what brings 30% or more gets here. Any dip in the price would eat a smaller profit',
  },
)

/** Список того, что выгодно купить в одной игре. Без game — во всех сразу. */
export function GameFinds({ game }: { game?: ParsedGame }) {
  const t = useTexts()
  const format = useFormat()
  const sorts = useFlipSorts()
  const [, setParams] = useSearchParams()
  const filters = useUrlFilters({ q: '', demand: 'warm', margin: '30', sort: 'year', tested: 'yes', page: '1' })
  const { q, demand, margin, sort } = filters.values
  const isTested = filters.values.tested === 'yes'
  const page = Number(filters.values.page)
  const query = useFinds({
    game: game?.app_id ?? '',
    q,
    sort: sort as FlipSort,
    demand: demand as FindsFilter['demand'],
    margin: Number(margin) || 0,
    is_tested: isTested,
    page,
  })
  const isFiltered = q !== '' || demand !== 'any' || margin !== '30' || isTested
  const showAll = () => setParams({ ...(game && { game: game.app_id }), demand: 'any', tested: 'no' }, { replace: true })

  return (
    <QueryState query={query} lines={8}>
      {(finds) =>
        finds.priced === 0 ? (
          <Empty icon={Hourglass} title={t.soon}>
            {t.soonText}
          </Empty>
        ) : (
          <>
            <Toolbar>
              <SearchField value={q} onChange={filters.set('q')} />
              <Picker label={t.demand} value={demand} onChange={filters.set('demand')} options={DEMANDS.map((value) => ({ value, label: t.demands[value] }))} />
              <Picker
                label={t.margin}
                value={margin}
                onChange={filters.set('margin')}
                options={MARGINS.map((value) => ({ value: String(value), label: t.from(format.percent(value)) }))}
              />
              <Picker label={t.sort} value={sort} onChange={filters.set('sort')} options={sorts} />
              <Switch label={t.tested} isOn={isTested} onChange={(isOn) => filters.set('tested')(isOn ? 'yes' : 'no')} />
              {finds.count > 0 && (
                <Summary help={(finds.year_profit > 0 ? t.yearHelp : '') + t.priced(finds.priced)}>
                  {t.found(finds.count)}
                  {finds.year_profit > 0 && t.year(format.bigMoney(finds.year_profit), format.bigMoney(finds.total))}
                </Summary>
              )}
            </Toolbar>
            {finds.count > 0 ? (
              <>
                <FlipTable flips={finds.rows} isStale={query.isPlaceholderData} withYear />
                <Pager page={page} size={finds.page_size} count={finds.count} onChange={(next) => filters.set('page')(String(next))} />
              </>
            ) : isFiltered ? (
              <NothingFound onReset={showAll} />
            ) : (
              <Empty icon={ScanSearch} title={t.nothing}>
                {t.nothingText}
              </Empty>
            )}
          </>
        )
      }
    </QueryState>
  )
}
