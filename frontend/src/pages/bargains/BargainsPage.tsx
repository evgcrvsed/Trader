import { BadgePercent, Layers } from 'lucide-react'

import { useBargains, useSettings, type BargainsFilter } from '@/api/queries'
import type { Bargain } from '@/api/types'
import { useUrlFilters } from '@/app/useUrlFilters'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Badge, Card, Empty, LinkButton, Note, NothingFound, Pager, Picker, Progress, QueryState, SearchField, Small, Stat, Stats, Table, Toolbar, type Column } from '@/ui'

import { BargainDetails } from './BargainDetails'
import { BargainsFrame } from './BargainsFrame'
import css from './BargainsPage.module.css'

const useTexts = defineTexts(
  {
    good: 'Окупятся карточками',
    goodHint: 'цены карточек проверены на маркете',
    maybe: (count: number) => `и ещё ${ru.number(count)}, похоже, окупятся: проверяю`,
    best: 'Лучший заработок с одной',
    checked: 'Проверено игр',
    searching: 'Ещё ищу: сначала проверяю самые многообещающие игры',
    seen: (when: string) => `скидки прочитаны ${when}`,
    search: 'Поиск по названию',
    show: 'Показать',
    shows: { good: 'только выгодные', all: 'все проверенные' },
    sort: 'Порядок',
    sorts: { profit: 'больше заработок', margin: 'больше процент', price: 'дешевле' },
    how: 'Нажми на игру, чтобы увидеть её карточки и расчёт. Купленную игру бот найдёт сам и выбьет из неё карточки',
    cardsOff: 'Покупать игры пока рано: выбивание карточек выключено',
    toCards: 'К карточкам',
    game: 'Игра',
    pack: (count: number) => `набор, ${ru.count(count, 'игра', 'игры', 'игр')}`,
    price: 'Цена',
    drops: 'Выпадет',
    cards: (count: number) => ru.count(count, 'карточка', 'карточки', 'карточек'),
    income: 'Придёт за них',
    incomeHint: 'После комиссии Steam. Какие карточки выпадут, заранее не известно, поэтому считаем по средней',
    profit: 'Заработок',
    pending: 'уточняю цены',
    rough: 'примерно',
    off: { title: 'Тут появятся игры, которые выгодно купить', text: 'Включи, и бот прочитает распродажу Steam' },
    starting: { title: 'Начинаю читать распродажу Steam', text: 'Первые игры появятся через несколько минут' },
    nothingYet: { title: 'Выгодных пока не нашлось', text: 'Ищу дальше' },
    nothing: { title: 'Сейчас выгодных игр нет', text: 'Карточки стоят дешевле самих игр. Бот ещё вернётся к распродаже сам' },
  },
  {
    good: 'Pay off with cards',
    goodHint: 'the card prices are checked on the market',
    maybe: (count: number) => `and ${en.number(count)} more look promising: checking`,
    best: 'Best profit from one',
    checked: 'Games checked',
    searching: 'Still searching: the most promising games are checked first',
    seen: (when: string) => `the sale was read ${when}`,
    search: 'Search by name',
    show: 'Show',
    shows: { good: 'only worthwhile', all: 'all checked' },
    sort: 'Order',
    sorts: { profit: 'more profit', margin: 'higher percent', price: 'cheaper' },
    how: 'Click a game to see its cards and the arithmetic. The bot will find a game you bought and farm its cards by itself',
    cardsOff: 'Too early to buy games: card farming is turned off',
    toCards: 'To the cards',
    game: 'Game',
    pack: (count: number) => `package, ${en.count(count, 'game', 'games')}`,
    price: 'Price',
    drops: 'Will drop',
    cards: (count: number) => en.count(count, 'card', 'cards'),
    income: 'You get',
    incomeHint: 'After the Steam fee. Nobody knows which cards will drop, so we count by the average',
    profit: 'Profit',
    pending: 'checking prices',
    rough: 'roughly',
    off: { title: 'Games worth buying will appear here', text: 'Turn it on and the bot will read the Steam sale' },
    starting: { title: 'Starting to read the Steam sale', text: 'The first games will appear in a few minutes' },
    nothingYet: { title: 'Nothing worthwhile yet', text: 'Still searching' },
    nothing: { title: 'No worthwhile games now', text: 'The cards are cheaper than the games. The bot will go through the sale again by itself' },
  },
)

/** Игры со скидкой, карточки из которых стоят дороже самой игры. */
export function BargainsPage() {
  const t = useTexts()
  const format = useFormat()
  const { values, set, reset } = useUrlFilters({ q: '', show: 'good', sort: 'profit', page: '1' })
  const page = Number(values.page)
  const bargains = useBargains({ q: values.q, sort: values.sort as BargainsFilter['sort'], is_all: values.show === 'all', page })
  const switches = useSettings().data?.switches

  const columns: Column<Bargain>[] = [
    {
      key: 'game',
      title: t.game,
      render: (bargain) => (
        <div className={css.game}>
          <img src={bargain.image} alt="" loading="lazy" />
          <div>
            <a href={bargain.url} target="_blank" rel="noreferrer">
              {bargain.name}
            </a>
            <p>
              <Badge tone="good">−{bargain.discount}%</Badge>
              {bargain.games_count > 1 && <Badge icon={Layers}>{t.pack(bargain.games_count)}</Badge>}
            </p>
          </div>
        </div>
      ),
    },
    { key: 'price', title: t.price, isNumber: true, render: (bargain) => format.money(bargain.price) },
    { key: 'drops', title: t.drops, isNumber: true, isWideOnly: true, render: (bargain) => t.cards(bargain.drops) },
    { key: 'income', title: t.income, hint: t.incomeHint, isNumber: true, render: (bargain) => format.money(bargain.income) },
    {
      key: 'profit',
      title: t.profit,
      isNumber: true,
      render: (bargain) => (
        <>
          <strong>{format.profit(bargain.profit)}</strong>
          <Small>{bargain.precision === 'sales' ? format.percent(bargain.margin) : bargain.is_pending ? t.pending : t.rough}</Small>
        </>
      ),
    },
  ]

  return (
    <BargainsFrame>
      <QueryState query={bargains} lines={8}>
        {(data) => {
          const isFiltered = values.q !== '' || values.show === 'all'
          const isSearching = data.total > data.known
          const empty = !switches?.bargains ? t.off : !data.seen_at ? t.starting : isSearching ? t.nothingYet : t.nothing
          return (
            <>
              {data.seen_at && (
                <Stats>
                  <Stat label={t.good} value={format.number(data.good)} hint={data.maybe > 0 ? t.maybe(data.maybe) : t.goodHint} />
                  <Stat label={t.checked} value={`${format.number(data.known)} / ${format.number(data.total)}`} hint={t.seen(format.fromNow(data.seen_at))} />
                  {data.rows[0]?.precision === 'sales' && values.sort === 'profit' && page === 1 && <Stat label={t.best} value={format.profit(data.rows[0].profit)} hint={data.rows[0].name} />}
                </Stats>
              )}
              {switches?.bargains && isSearching && (
                <Card>
                  <p className={css.searching}>{t.searching}</p>
                  <Progress value={data.known} total={data.total} label={t.checked} color="var(--accent)" />
                </Card>
              )}
              {switches && !switches.cards && data.count > 0 && (
                <Note tone="warn" action={<LinkButton to="/cards" size="small">{t.toCards}</LinkButton>}>
                  {t.cardsOff}
                </Note>
              )}
              <Toolbar>
                <SearchField value={values.q} onChange={set('q')} placeholder={t.search} />
                <Picker
                  label={t.show}
                  value={values.show}
                  onChange={set('show')}
                  options={(['good', 'all'] as const).map((value) => ({ value, label: t.shows[value] }))}
                />
                <Picker
                  label={t.sort}
                  value={values.sort}
                  onChange={set('sort')}
                  options={(['profit', 'margin', 'price'] as const).map((value) => ({ value, label: t.sorts[value] }))}
                />
              </Toolbar>
              {data.rows.length > 0 ? (
                <>
                  <p className={css.how}>{t.how}</p>
                  <Table columns={columns} rows={data.rows} getKey={(bargain) => bargain.id} renderDetails={(bargain) => <BargainDetails bargain={bargain} />} isStale={bargains.isPlaceholderData} />
                  <Pager page={page} size={data.page_size} count={data.count} onChange={(next) => set('page')(String(next))} />
                </>
              ) : isFiltered ? (
                <NothingFound onReset={reset} />
              ) : (
                <Empty icon={BadgePercent} title={empty.title}>
                  {empty.text}
                </Empty>
              )}
            </>
          )
        }}
      </QueryState>
    </BargainsFrame>
  )
}
